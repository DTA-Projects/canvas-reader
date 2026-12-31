"""Command-line interface: init, whoami, list, sync, status."""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from pathlib import Path

import requests

from . import __version__
from .canvas import API, AuthExpired, Canvas, CanvasError, RateLimited
from .publish import PublishError, publish_markdown
from .store import (
    Config,
    ConfigError,
    cookie_header,
    load_config,
    load_manifest,
    normalize_host,
    save_manifest,
    write_env_file,
)
from .sync import sync_course

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_AUTH = 2
EXIT_CONFIG = 3

COURSES_QUERY = (
    f"{API}/courses"
    "?enrollment_type=student&enrollment_state=active"
    "&state[]=available&state[]=completed&per_page=100"
)


class CliError(Exception):
    """Bad user input or an impossible request."""


def _client() -> tuple[Config, Canvas]:
    cfg = load_config()
    return cfg, Canvas(cfg)


def _courses(client: Canvas) -> list[dict]:
    return client.get_list(COURSES_QUERY)


def _match_course(courses: list[dict], needle: str | None) -> list[dict]:
    if not needle:
        return courses
    want = needle.lower()
    exact = [c for c in courses if want == str(c["id"])]
    if exact:
        return exact
    if want.isdecimal():
        raise CliError(f"no course matches {needle!r} — run canvas list")
    hits = [
        c
        for c in courses
        if want in c["name"].lower() or want in str(c.get("course_code", "")).lower()
    ]
    if not hits:
        raise CliError(f"no course matches {needle!r} — run `canvas list` to see what's available")
    return hits


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------


def cmd_init(args: argparse.Namespace) -> int:
    env_path = Path(".env")
    if env_path.exists() and not args.force:
        raise CliError(f"{env_path} already exists — edit it directly, or re-run with --force")

    host = input("Canvas URL [https://yourschool.instructure.com]: ").strip()
    if not host:
        raise CliError("a Canvas URL is required")
    host = normalize_host(host)

    print("Authentication:")
    print("  [1] API token  (Canvas → Account → Profile → Approved Integrations)")
    print("  [2] session cookie  (log in, F12 → Application → Cookies → _canvas_session)")
    mode = input("Choose 1 or 2: ").strip()

    token = session = None
    if mode == "1":
        token = getpass.getpass("API token: ").strip()
        if not token:
            raise CliError("empty token")
    elif mode == "2":
        session = getpass.getpass("_canvas_session value: ").strip()
        if not session:
            raise CliError("empty session cookie")
    else:
        raise CliError("choose 1 or 2")

    # Validate the entered values, not any older environment credentials, before saving.
    cfg = Config(
        host=host,
        token=token,
        cookie=cookie_header(session) if session else None,
        content_dir=Path("content"),
    )
    me = Canvas(cfg).get_obj(f"{API}/users/self/profile")
    write_env_file(env_path, host, token, session)
    print(f"✔ wrote {env_path} (keep it private)")
    print(f"✔ signed in as {me.get('name', '?')} ({cfg.auth_mode} mode) — next: canvas sync")
    return EXIT_OK


def cmd_whoami(args: argparse.Namespace) -> int:
    cfg, client = _client()
    me = client.get_obj(f"{API}/users/self/profile")
    info = {
        "id": me.get("id"),
        "name": me.get("name"),
        "login": me.get("login_id") or me.get("email"),
        "auth": cfg.auth_mode,
        "host": cfg.host,
    }
    if args.json:
        print(json.dumps(info, indent=2))
    else:
        print(f"✔ {info['name']} <{info['login']}> — {info['auth']} auth @ {info['host']}")
    return EXIT_OK


def cmd_list(args: argparse.Namespace) -> int:
    cfg, client = _client()
    courses = _courses(client)
    if args.json:
        print(
            json.dumps(
                [{"id": c["id"], "code": c.get("course_code"), "name": c["name"]} for c in courses],
                indent=2,
            )
        )
    else:
        if not courses:
            print("No active student courses found.")
        for c in courses:
            print(f"{c['id']:>8}  {c.get('course_code') or '-':<20}  {c['name']}")
        print(f'\n{len(courses)} course(s). Sync one with: canvas sync "<name or id>"')
    return EXIT_OK


def cmd_sync(args: argparse.Namespace) -> int:
    cfg, client = _client()
    courses = _match_course(_courses(client), args.course)
    manifest = load_manifest(cfg.content_dir)
    results = []
    exit_code = EXIT_OK
    for course in courses:
        print(f"→ syncing: {course['name']}", file=sys.stderr)
        entry = manifest["courses"].setdefault(str(course["id"]), {})
        entry.update(
            {
                "name": course["name"],
                "books_sync_state" if args.books_only else "sync_state": "in-progress",
            }
        )
        save_manifest(cfg.content_dir, manifest)
        try:
            result = sync_course(
                client, course, cfg, manifest, books_only=args.books_only, force=args.force
            )
        except (CanvasError, requests.exceptions.RequestException, OSError) as exc:
            # A failed course cannot be reported as a completed fresh snapshot.
            entry = manifest["courses"].setdefault(str(course["id"]), {})
            entry["name"] = course["name"]
            entry["books_sync_state" if args.books_only else "sync_state"] = "failed"
            save_manifest(cfg.content_dir, manifest)
            message = str(exc) if isinstance(exc, CanvasError) else type(exc).__name__
            results.append(
                {"id": course["id"], "name": course["name"], "status": "failed", "error": message}
            )
            print(f"✖ {course['name']}: {message}", file=sys.stderr)
            exit_code = EXIT_AUTH if isinstance(exc, AuthExpired) else EXIT_ERROR
            if isinstance(exc, (AuthExpired, RateLimited, requests.exceptions.RequestException)):
                break
            continue
        save_manifest(cfg.content_dir, manifest)
        results.append(result)
        if result["status"] == "partial":
            exit_code = EXIT_ERROR
        if not args.json:
            verb = (
                "PDFs only"
                if args.books_only
                else f"{result['pages']} pages, {result['files']} files"
            )
            print(f"{result['status']}: {result['name']} — {verb}")
        for warning in result["warnings"]:
            print(f"⚠ {result['name']}: {warning}", file=sys.stderr)
    if args.json:
        print(json.dumps(results, indent=2))
    elif results:
        print(f"\nContent is in {cfg.content_dir.resolve()}")
    if cfg.study_repo:
        print("Publishing is separate: use canvas publish --help.", file=sys.stderr)
    return exit_code


def cmd_publish(args: argparse.Namespace) -> int:
    cfg = load_config(require_auth=False)
    entries = load_manifest(cfg.content_dir)["courses"]
    if args.all == bool(args.course):
        raise CliError("select a course ID or --all (not both)")
    ids = sorted(entries) if args.all else [args.course]
    try:
        result = publish_markdown(cfg, ids, dry_run=args.dry_run)
    except PublishError as exc:
        raise CliError(str(exc)) from None
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Publish {result['status']}: {len(result['files'])} generated Markdown files")
        for name in result["files"]:
            print(f"  {name}")
    return EXIT_OK


def cmd_status(args: argparse.Namespace) -> int:
    cfg = load_config(require_auth=False)
    manifest = load_manifest(cfg.content_dir)
    rows = []
    for course_id, entry in sorted(manifest["courses"].items()):
        course_dir = cfg.content_dir / "courses" / entry.get("slug", course_id)
        pages = (
            len(list((course_dir / "pages").glob("*.md"))) if (course_dir / "pages").exists() else 0
        )
        pdfs = (
            len(list((course_dir / "files").glob("*.pdf")))
            if (course_dir / "files").exists()
            else 0
        )
        rows.append(
            {
                "id": int(course_id),
                "name": entry.get("name"),
                "pages": pages,
                "pdfs": pdfs,
                "synced_at": entry.get("synced_at"),
                "sync_state": entry.get("sync_state", "unknown"),
                "books_synced_at": entry.get("books_synced_at"),
                "books_sync_state": entry.get("books_sync_state", "unknown"),
            }
        )
    if args.json:
        print(json.dumps(rows, indent=2))
    elif not rows:
        print("Nothing synced yet — run `canvas sync`.")
    else:
        for row in rows:
            when = (row["synced_at"] or "never").replace("T", " ")
            counts = f"{row['pages']:>3} pages  {row['pdfs']:>3} pdfs"
            print(f"{row['id']:>8}  {counts}  {when}  {row['sync_state']}  {row['name']}")
            if row["books_synced_at"]:
                print(
                    f"          PDFs refreshed: {row['books_synced_at']} "
                    f"({row['books_sync_state']})"
                )
    if not args.json and cfg.textbooks_dir:
        print(f"Textbooks: {cfg.textbooks_dir}")
    return EXIT_OK


# ---------------------------------------------------------------------------
# parser
# ---------------------------------------------------------------------------


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="canvas",
        description="Sync Canvas courses to local Markdown + PDF files.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="interactive setup: write .env and verify login")
    p.add_argument("--force", action="store_true", help="overwrite an existing .env")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("whoami", help="verify credentials")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_whoami)

    p = sub.add_parser("list", help="list your courses")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("sync", help="download courses (pages + files) locally")
    p.add_argument("course", nargs="?", help="course name, code, or id (default: all)")
    p.add_argument("--books-only", action="store_true", help="only download PDF textbooks")
    p.add_argument("--force", action="store_true", help="re-download even if unchanged")
    p.add_argument("--json", action="store_true", help="machine-readable summary")
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser(
        "publish", help="explicitly publish generated Markdown to a private GitHub repo"
    )
    p.add_argument("course", nargs="?", help="cached course ID")
    p.add_argument("--all", action="store_true", help="explicitly select every cached course")
    p.add_argument(
        "--dry-run", action="store_true", help="preview files locally without contacting GitHub"
    )
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_publish)

    p = sub.add_parser("status", help="show what has been synced")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_status)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return args.func(args)
    except AuthExpired as exc:
        print(f"✖ {exc}", file=sys.stderr)
        return EXIT_AUTH
    except ConfigError as exc:
        print(f"✖ {exc}", file=sys.stderr)
        return EXIT_CONFIG
    except RateLimited as exc:
        print(f"✖ {exc}", file=sys.stderr)
        return EXIT_ERROR
    except CanvasError as exc:
        print(f"✖ {exc}", file=sys.stderr)
        return EXIT_ERROR
    except CliError as exc:
        print(f"✖ {exc}", file=sys.stderr)
        return EXIT_ERROR
    except requests.exceptions.RequestException as exc:
        print(f"✖ cannot reach Canvas: {type(exc).__name__}", file=sys.stderr)
        print("  → check CANVAS_HOST in .env, your network/VPN, then retry", file=sys.stderr)
        return EXIT_ERROR
    except OSError as exc:
        print(f"✖ local file operation failed: {type(exc).__name__}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        print("\n✖ interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
