"""Publishing security and offline Git integration (no real GitHub or credentials)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import responses

from canvas_reader import publish
from canvas_reader.cli import main
from canvas_reader.publish import PublishError, publish_markdown
from canvas_reader.store import Config, save_manifest

HOST = "https://school.instructure.com"


def _cfg(content_dir: Path, study_repo: Path | None = None) -> Config:
    return Config(HOST, None, None, content_dir, study_repo=str(study_repo) if study_repo else None)


def _make_content(content: Path) -> None:
    manifest = {"courses": {}}
    for cid in ("101", "202"):
        slug = f"{cid}-sample-course"
        course = content / "courses" / slug
        (course / "pages").mkdir(parents=True)
        (course / "README.md").write_text("# Sample Course\n", encoding="utf-8")
        (course / "modules.md").write_text("# Modules\n", encoding="utf-8")
        (course / "pages" / "week-1.md").write_text("## Week 1\n", encoding="utf-8")
        (course / "pages" / "unmanaged.md").write_text("private note", encoding="utf-8")
        (course / "files").mkdir()
        (course / "files" / "book.pdf").write_bytes(b"%PDF-1.4 fake textbook")
        manifest["courses"][cid] = {
            "slug": slug,
            "sync_state": "complete",
            "synced_at": "2026-10-01",
            "pages": {"week-1": {"name": "week-1.md"}},
        }
    save_manifest(content, manifest)


def _remote_files(bare: Path) -> set[str]:
    out = subprocess.run(
        ["git", f"--git-dir={bare}", "ls-tree", "-r", "--name-only", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return set(out.stdout.splitlines())


@pytest.fixture
def local_cfg(tmp_path, study_remote, monkeypatch):
    content = tmp_path / "content"
    _make_content(content)
    # Only the visibility preflight is mocked; real local git exercises clone/stage/push.
    monkeypatch.setattr(publish, "_private_remote", lambda url: url)
    return _cfg(content, study_remote)


def test_missing_study_repo(tmp_path):
    with pytest.raises(PublishError, match="not configured"):
        publish_markdown(_cfg(tmp_path), ["101"])


def test_only_selected_generated_markdown_is_pushed(local_cfg, study_remote):
    old_checkout = local_cfg.content_dir / ".study-materials"
    old_checkout.mkdir()
    (old_checkout / "private-note.md").write_text("do not publish", encoding="utf-8")
    result = publish_markdown(local_cfg, ["101"])
    assert result["status"] == "pushed"
    assert _remote_files(study_remote) == {
        "Calculus/My Notes.md",
        "canvas/101-sample-course/README.md",
        "canvas/101-sample-course/modules.md",
        "canvas/101-sample-course/pages/week-1.md",
    }
    assert (old_checkout / "private-note.md").exists()


def test_second_publish_is_a_noop(local_cfg):
    assert publish_markdown(local_cfg, ["101"])["status"] == "pushed"
    assert publish_markdown(local_cfg, ["101"])["status"] == "unchanged"


def test_dry_run_never_invokes_git_or_gh(local_cfg, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("dry run must not invoke external commands")

    monkeypatch.setattr(publish, "_run", unexpected)
    result = publish_markdown(local_cfg, ["101"], dry_run=True)
    assert result["status"] == "preview"
    assert len(result["files"]) == 3


def test_missing_generated_page_fails_before_push(local_cfg, study_remote):
    (local_cfg.content_dir / "courses/101-sample-course/pages/week-1.md").unlink()
    with pytest.raises(PublishError, match="missing generated files"):
        publish_markdown(local_cfg, ["101"])
    assert _remote_files(study_remote) == {"Calculus/My Notes.md"}


def test_remote_files_outside_current_plan_are_not_deleted(local_cfg, study_remote):
    publish_markdown(local_cfg, ["101", "202"])
    publish_markdown(local_cfg, ["101"])
    assert "canvas/202-sample-course/pages/week-1.md" in _remote_files(study_remote)


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/a/b",
        "https://example.com/a/b",
        "https://user:secret@github.com/a/b",
        "https://github.com/a/b?token=x",
        "-x",
    ],
)
def test_invalid_remote_rejected(url):
    with pytest.raises(PublishError, match="GitHub|github.com"):
        publish._private_remote(url)


@pytest.mark.parametrize("visibility", ["public", "internal", "", "unknown"])
def test_not_private_rejected(monkeypatch, visibility):
    monkeypatch.setattr(publish, "_run", lambda *args, **kwargs: visibility)
    with pytest.raises(PublishError, match="verified private"):
        publish._private_remote("https://github.com/example/study.git")


def test_private_repo_is_verified(monkeypatch):
    commands = []

    def run(args, **kwargs):
        commands.append(args)
        return "private"

    monkeypatch.setattr(publish, "_run", run)
    url = "git@github.com:example/study.git"
    assert publish._private_remote(url) == url
    assert commands == [
        ["gh", "api", "--hostname", "github.com", "repos/example/study", "--jq", ".visibility"]
    ]


def test_failed_visibility_check_is_closed(monkeypatch):
    def fail(*args, **kwargs):
        raise PublishError("unavailable")

    monkeypatch.setattr(publish, "_run", fail)
    with pytest.raises(PublishError, match="cannot verify"):
        publish._private_remote("https://github.com/example/study.git")


@responses.activate
def test_sync_never_publishes(monkeypatch, tmp_path, study_remote, tiny_pdf, capsys):
    from test_cli import _mock_canvas

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CANVAS_HOST", HOST)
    monkeypatch.setenv("CANVAS_SESSION", "session-cookie-value")
    monkeypatch.delenv("CANVAS_API_TOKEN", raising=False)
    monkeypatch.setenv("CONTENT_DIR", str(tmp_path / "content"))
    monkeypatch.setenv("STUDY_REPO", str(study_remote))
    _mock_canvas(responses, tiny_pdf=tiny_pdf)
    assert main(["sync", "--json"]) == 0
    assert "Publishing is separate" in capsys.readouterr().err
    assert _remote_files(study_remote) == {"Calculus/My Notes.md"}
    monkeypatch.setattr(publish, "_private_remote", lambda url: url)
    assert main(["publish", "101", "--dry-run", "--json"]) == 0
    assert _remote_files(study_remote) == {"Calculus/My Notes.md"}
    assert main(["publish", "101", "--json"]) == 0
    assert "canvas/101-sample-course/pages/week-1.md" in _remote_files(study_remote)
