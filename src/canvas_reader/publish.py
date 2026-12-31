"""Explicit, narrowly scoped export of generated Markdown to a private GitHub repo."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from .store import Config, load_manifest, slugify

SUBTREE = "canvas"
# The old persistent checkout is deliberately no longer used or deleted.
CLONE_NAME = ".study-materials"


class PublishError(Exception):
    """Publishing failed; the local Canvas cache is unchanged."""


def _run(args: list[str], *, cwd: Path | None = None) -> str:
    # Do not pass Canvas credentials to Git, credential helpers or gh.
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in ("CANVAS_API_TOKEN", "CANVAS_SESSION") and not key.startswith("GIT_")
    }
    env.update({"GIT_TERMINAL_PROMPT": "0", "GH_PROMPT_DISABLED": "1"})
    try:
        proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, env=env, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        raise PublishError(f"{args[0]} is unavailable or timed out") from None
    if proc.returncode != 0:
        # Git diagnostics may contain credential-bearing URLs or private paths.
        raise PublishError(f"{args[0]} {args[1]} failed (exit {proc.returncode})")
    return proc.stdout.strip()


def _private_remote(url: str) -> str:
    """Accept only canonical GitHub remotes; fail closed if visibility is unknown."""
    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
        r"([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?",
        url,
    )
    if not match or match[2] in (".", ".."):
        raise PublishError("STUDY_REPO must be a github.com HTTPS or SSH repository URL")
    repo = f"{match[1]}/{match[2]}"
    try:
        visibility = _run(
            ["gh", "api", "--hostname", "github.com", f"repos/{repo}", "--jq", ".visibility"]
        )
    except PublishError:
        raise PublishError(
            "cannot verify repository privacy; install and authenticate gh"
        ) from None
    if visibility != "private":
        raise PublishError("destination must be a verified private GitHub repository")
    return url.rstrip("/")


def _plain_file(root: Path, relative: str) -> Path:
    """Reject traversal and symlinks when selecting or copying generated files."""
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts or not rel.parts:
        raise PublishError("invalid path in the local manifest")
    path = root
    for part in rel.parts:
        path /= part
        if path.is_symlink():
            raise PublishError("refusing to publish through a symbolic link")
    if not path.resolve().is_relative_to(root.resolve()):
        raise PublishError("generated path escapes its root")
    return path


def _page_filename(url: str, metadata: object) -> str:
    # Old manifests stored just timestamps. The generated filename is recoverable.
    name = metadata.get("name") if isinstance(metadata, dict) else slugify(url) + ".md"
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9-]+\.md", name):
        raise PublishError("invalid page filename in manifest; sync the course again")
    return name


def publish_plan(cfg: Config, course_ids: list[str]) -> dict[str, Path]:
    """Select only recorded generated pages, modules and syllabi for named courses."""
    manifest = load_manifest(cfg.content_dir)
    courses_root = cfg.content_dir / "courses"
    if courses_root.is_symlink():
        raise PublishError("refusing a symbolic-link courses directory")
    plan: dict[str, Path] = {}
    for course_id in course_ids:
        entry = manifest["courses"].get(course_id)
        if not entry or not entry.get("synced_at") or entry.get("sync_state") != "complete":
            raise PublishError(f"course {course_id} needs a successful full sync before publishing")
        slug = entry.get("slug", course_id)
        if not isinstance(slug, str) or not re.fullmatch(r"[0-9]+(?:-[a-z0-9-]+)?", slug):
            raise PublishError("invalid course directory in manifest")
        if slug.split("-", 1)[0] != course_id:
            raise PublishError("course directory does not match selected course ID")
        names = ["README.md", "modules.md"]
        names += [
            f"pages/{_page_filename(url, metadata)}"
            for url, metadata in sorted(entry.get("pages", {}).items())
        ]
        for name in names:
            src = _plain_file(courses_root, f"{slug}/{name}")
            if not src.is_file():
                raise PublishError(f"course {course_id} has missing generated files; sync it again")
            plan[f"{SUBTREE}/{slug}/{name}"] = src
    if not plan:
        raise PublishError("no complete courses selected")
    return plan


def publish_markdown(cfg: Config, course_ids: list[str], *, dry_run: bool = False) -> dict:
    """Export a reviewed list of generated files using a disposable checkout.

    Existing remote files outside the plan are never staged, modified, or deleted.
    A fresh checkout makes retries safe and cannot discard users' local commits.
    """
    if not cfg.study_repo:
        raise PublishError("STUDY_REPO is not configured")
    # Dry-run is local-only: do not query gh or Git, or expose the remote URL.
    plan = publish_plan(cfg, course_ids)
    result = {"courses": course_ids, "files": sorted(plan), "status": "preview"}
    if dry_run:
        return result
    remote = _private_remote(cfg.study_repo)
    with TemporaryDirectory(prefix="canvas-publish-") as folder:
        clone = Path(folder) / "repository"
        _run(["git", "clone", "--quiet", "--", remote, str(clone)])
        # Git URL rewriting / pushurl must not bypass the checked destination.
        for args in (
            ["git", "remote", "get-url", "origin"],
            ["git", "remote", "get-url", "--push", "origin"],
        ):
            if _run(args, cwd=clone).rstrip("/") != remote:
                raise PublishError("Git rewrote the verified destination; refusing to publish")
        for rel, src in plan.items():
            dest = _plain_file(clone, rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        paths = sorted(plan)
        for start in range(0, len(paths), 64):
            _run(["git", "add", "--", *paths[start : start + 64]], cwd=clone)
        staged = _run(["git", "diff", "--cached", "--name-only", "-z"], cwd=clone).split("\0")
        staged = {path for path in staged if path}
        if not staged.issubset(plan):
            raise PublishError("unexpected staged paths; refusing to commit")
        if not staged:
            result["status"] = "unchanged"
            return result
        _run(
            [
                "git",
                "-c",
                "user.name=canvas-reader",
                "-c",
                "user.email=canvas-reader@users.noreply.github.com",
                "commit",
                "--quiet",
                "-m",
                f"canvas publish · {date.today().isoformat()}",
            ],
            cwd=clone,
        )
        _private_remote(cfg.study_repo)  # verify again immediately before upload
        _run(["git", "push", "--quiet", "origin", "HEAD"], cwd=clone)
        result["status"] = "pushed"
    return result
