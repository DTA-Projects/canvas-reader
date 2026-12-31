"""Course discovery, incremental synchronization, and Markdown rendering."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from .canvas import API, AuthExpired, Canvas, CanvasError, RateLimited
from .convert import extract_pdf_text, html_to_markdown, rewrite_links
from .store import Config, safe_filename, slugify, write_text


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _page_name(url: str) -> str:
    return slugify(url) + ".md"


# ---------------------------------------------------------------------------
# sync internals
# ---------------------------------------------------------------------------


def _record_name(record: object) -> str | None:
    name = record.get("name") if isinstance(record, dict) else None
    return (
        name
        if isinstance(name, str) and re.fullmatch(r"[a-z0-9-]{1,128}(?:\.[a-z0-9]{1,10})?", name)
        else None
    )


def _download_files(
    client: Canvas,
    files: list[dict],
    course_dir: Path,
    entry: dict,
    *,
    force: bool,
    pdfs_only: bool,
    warnings: list[str],
) -> tuple[dict[int, str], bool]:
    """Reuse stable file names and reliable metadata; report missing content."""
    names: dict[int, str] = {}
    owners = {name: fid for fid, record in entry.items() if (name := _record_name(record))}
    dest_dir = course_dir / "files"
    partial = False
    for file in files:
        file_id = file["id"]
        key = str(file_id)
        known = entry.get(key) or {}
        display = file.get("display_name") or file.get("filename") or f"file-{file_id}"
        base = safe_filename(display, fallback=f"file-{file_id}")
        name = _record_name(known) or base
        if owners.get(name, key) != key or (name not in owners and (dest_dir / name).exists()):
            name = f"{file_id}-{base}"
            counter = 2
            while owners.get(name, key) != key or (
                name not in owners and (dest_dir / name).exists()
            ):
                name = f"{file_id}-{counter}-{base}"
                counter += 1
        owners[name] = key
        dest = dest_dir / name
        is_pdf = name.endswith(".pdf")
        if pdfs_only and not is_pdf:
            continue
        url = file.get("url")
        if not url:
            warnings.append(f"file {file_id} is unavailable; cached data may be stale")
            partial = True
            continue
        updated = file.get("updated_at") or file.get("modified_at")
        size = file.get("size")
        unchanged = (
            not force
            and updated is not None
            and known.get("updated_at") == updated
            and known.get("name") == name
            and known.get("size") == size
            and isinstance(size, int)
            and dest.is_file()
            and not dest.is_symlink()
            and dest.stat().st_size == size
        )
        if not unchanged:
            magic = b"%PDF-" if is_pdf else None
            try:
                client.download(
                    url, dest, magic=magic, expected_size=size if isinstance(size, int) else None
                )
            except (AuthExpired, RateLimited):
                raise
            except CanvasError as exc:
                # Retry only a verifier-like rejection, not auth, throttling or server errors.
                if exc.status not in (403, 404):
                    raise
                fresh = client.get_obj(f"{API}/files/{file_id}")
                if not fresh.get("url"):
                    raise
                client.download(
                    fresh["url"],
                    dest,
                    magic=magic,
                    expected_size=size if isinstance(size, int) else None,
                )
            entry[key] = {"name": name, "size": size, "updated_at": updated}
        names[file_id] = name
        if is_pdf:
            sidecar = dest.with_suffix(".pdf.txt")
            if not unchanged or not sidecar.exists():
                if extract_pdf_text(dest) is None:
                    # Never leave a previous text extraction presented as current.
                    sidecar.unlink(missing_ok=True)
                    warnings.append(f"PDF {file_id} downloaded but text extraction failed")
            if sidecar.is_file() and sidecar.stat().st_size == 0:
                warnings.append(f"PDF {file_id} has no extractable text (possibly scanned)")
    return names, partial


def _write_pages(
    pages: list[dict],
    course_dir: Path,
    entry: dict,
    *,
    host: str,
    course_id: int,
    file_targets: dict[int, str],
    force: bool,
) -> dict[str, str]:
    """Assign unique stable names, then render only pages with accessible bodies."""
    names: dict[str, str] = {}
    taken: set[str] = set()
    # Reserve existing names before allocating new ones, even if names sort earlier.
    ordered = sorted(pages, key=lambda p: p["url"])
    for page in ordered:
        url = page["url"]
        if url not in entry:
            continue
        known = entry[url]
        name = _record_name(known) if isinstance(known, dict) else _page_name(url)
        if name and name.endswith(".md") and name not in taken:
            taken.add(name)
            names[url] = name
    for page in ordered:
        url = page["url"]
        if url in names:
            continue
        name = _page_name(url)
        if name in taken:
            base = slugify(url, max_len=60)
            digest = hashlib.sha256(url.encode()).hexdigest()[:16]
            name = f"{base}-{digest}.md"
            if name in taken:
                raise CanvasError("page filename collision")
        taken.add(name)
        names[url] = name
    page_targets = {f"/courses/{course_id}/pages/{url}": name for url, name in names.items()}
    new_entry = {}
    for page in pages:
        url = page["url"]
        name = names[url]
        dest = course_dir / "pages" / name
        text = rewrite_links(
            html_to_markdown(page["body"]),
            host=host,
            page_targets=page_targets,
            file_targets={fid: f"../files/{n}" for fid, n in file_targets.items()},
        )
        # Body was already fetched. Compare rendered text, including changed local links;
        # timestamps alone can be missing or stale.
        if force or not dest.is_file() or dest.read_text(encoding="utf-8") != text:
            write_text(dest, text)
        new_entry[url] = {"name": name, "updated_at": page.get("updated_at")}
    entry.clear()
    entry.update(new_entry)
    return names


def _due_suffix(item: dict) -> str:
    """' — due Oct 5, 2026 5:00 PM CDT' when Canvas provides a due date."""
    due = ((item.get("content_details") or {}).get("due_at") or "").strip()
    if not due:
        return ""
    try:
        moment = datetime.fromisoformat(due.replace("Z", "+00:00")).astimezone()
    except ValueError:
        return ""
    time_of_day = moment.strftime("%I:%M %p").lstrip("0")
    return f" — due {moment:%b} {moment.day}, {moment.year} {time_of_day} {moment:%Z}".rstrip()


def _item_line(
    item: dict,
    *,
    course_id: int,
    host: str,
    page_names: dict[str, str],
    file_names: dict[int, str],
) -> str:
    kind = item.get("type")
    title = (item.get("title") or "").strip() or "Untitled"

    if kind == "SubHeader":
        return f"### {title}"

    target = None
    if kind == "Page":
        name = page_names.get(item.get("page_url") or "")
        target = f"pages/{name}" if name else None
    elif kind == "File":
        name = file_names.get(item.get("content_id"))
        target = f"files/{name}" if name else None
    if not target:
        target = item.get("html_url") or item.get("external_url") or ""
    suffix = _due_suffix(item)
    if not target:
        return f"- {title}{suffix}"
    return f"- [{title}]({target}){suffix}"


def _fetch_modules(client: Canvas, course_id: int) -> list[dict]:
    """Module structure with due dates — available even when Files/Pages are hidden.

    include[]=items&content_details returns every item in one request; very
    large modules omit inline items, so the per-module fallback asks for them
    (with content_details too — that's where assignment/quiz due_at lives).
    """
    modules = client.get_list(
        f"{API}/courses/{course_id}/modules?include[]=items&include[]=content_details&per_page=100"
    )
    for module in modules:
        if "items" not in module:
            module["items"] = client.get_list(
                f"{API}/courses/{course_id}/modules/{module['id']}/items"
                "?include[]=content_details&per_page=100"
            )
    return modules


def _fetch_pages(
    client: Canvas, course_id: int, modules: list[dict], warnings: list[str]
) -> tuple[list[dict], bool]:
    """Recover module-linked pages when listing is denied; classify missing bodies."""
    try:
        listed = client.get_list(f"{API}/courses/{course_id}/pages?include[]=body&per_page=100")
    except (AuthExpired, RateLimited):
        raise
    except CanvasError as exc:
        if exc.status not in (403, 404):
            raise
        warnings.append("page listing denied — falling back to module items")
        listed = [
            {"url": item["page_url"]}
            for module in modules
            for item in module.get("items") or []
            if item.get("type") == "Page" and item.get("page_url")
        ]
    seen: set[str] = set()
    pages = []
    failed = 0
    for listed_page in listed:
        url = listed_page.get("url")
        if not isinstance(url, str) or not url:
            failed += 1
            continue
        if url in seen:
            continue
        seen.add(url)
        page = listed_page
        if page.get("body") is None:
            try:
                page = {
                    **page,
                    **client.get_obj(f"{API}/courses/{course_id}/pages/{quote(url, safe='')}"),
                }
            except (AuthExpired, RateLimited):
                raise
            except CanvasError as exc:
                if exc.status not in (403, 404):
                    raise
                failed += 1
                continue
        if not isinstance(page.get("body"), str):
            failed += 1
            continue
        pages.append({**page, "url": url})
    if failed:
        warnings.append(f"{failed} pages are inaccessible or have no readable body")
    return pages, bool(failed)


def _fetch_files(
    client: Canvas,
    course_id: int,
    modules: list[dict],
    extra_html: list[str | None],
    warnings: list[str],
) -> tuple[list[dict], bool]:
    """Course files; if the Files tab is disabled, follow module items and every
    /files/<id> link found in the syllabus and page bodies."""
    try:
        return client.get_list(f"{API}/courses/{course_id}/files?per_page=100"), False
    except (AuthExpired, RateLimited):
        raise
    except CanvasError as exc:
        if exc.status not in (403, 404):
            raise
        warnings.append("file listing denied — falling back to modules and links")

    ids: set[int] = set()
    for module in modules:
        for item in module.get("items") or []:
            if item.get("type") == "File" and item.get("content_id"):
                ids.add(int(item["content_id"]))
    for html in extra_html:
        ids.update(int(x) for x in re.findall(r"/files/(\d+)", html or ""))

    files: list[dict] = []
    failed = 0
    for file_id in sorted(ids):
        try:
            files.append(client.get_obj(f"{API}/files/{file_id}"))
        except (AuthExpired, RateLimited):
            raise
        except CanvasError as exc:
            if exc.status not in (403, 404):
                raise
            failed += 1
    if failed:
        warnings.append(f"{failed} linked files are inaccessible")
    return files, bool(failed)


def sync_course(
    client: Canvas,
    course: dict,
    cfg: Config,
    manifest: dict,
    *,
    books_only: bool,
    force: bool,
) -> dict:
    """Sync one course into content/courses/<id>-<slug>/ and update the manifest.

    Degrades per section: a denied Files/Pages listing falls back to module items
    and link scraping instead of aborting the whole sync.
    """
    course_id = course["id"]
    entry = manifest["courses"].setdefault(str(course_id), {})
    # Preserve the original folder for existing caches, even when a course is renamed.
    slug = entry.get("slug", f"{course_id}-{slugify(course['name'])}")
    if not isinstance(slug, str) or not re.fullmatch(rf"{course_id}(?:-[a-z0-9-]+)?", slug):
        raise CanvasError("invalid course directory in manifest")
    course_dir = cfg.content_dir / "courses" / slug
    entry.update({"name": course["name"], "slug": slug})
    file_entry = entry.setdefault("files", {})
    page_entry = entry.setdefault("pages", {})
    warnings: list[str] = []

    course_obj = client.get_obj(f"{API}/courses/{course_id}?include[]=syllabus_body")
    modules = _fetch_modules(client, course_id)
    pages, missing_pages = (
        ([], False) if books_only else _fetch_pages(client, course_id, modules, warnings)
    )
    files, missing_files = _fetch_files(
        client,
        course_id,
        modules,
        extra_html=[course_obj.get("syllabus_body"), *(p.get("body") for p in pages)],
        warnings=warnings,
    )
    file_names, missing_downloads = _download_files(
        client, files, course_dir, file_entry, force=force, pdfs_only=books_only, warnings=warnings
    )
    status = "partial" if missing_pages or missing_files or missing_downloads else "complete"
    if books_only:
        if status == "complete":
            entry["books_synced_at"] = _now()
        entry["books_sync_state"] = status
        entry.setdefault("sync_state", "books-only")
        return {
            "id": course_id,
            "name": course["name"],
            "slug": slug,
            "pages": 0,
            "files": len(file_names),
            "warnings": warnings,
            "status": status,
        }

    page_names = _write_pages(
        pages,
        course_dir,
        page_entry,
        host=cfg.host,
        course_id=course_id,
        file_targets=file_names,
        force=force,
    )

    page_targets = {f"/courses/{course_id}/pages/{u}": f"pages/{n}" for u, n in page_names.items()}
    file_targets = {fid: f"files/{n}" for fid, n in file_names.items()}

    # README: identity, syllabus, table of contents
    parts = [f"# {course['name']}", ""]
    if course.get("course_code"):
        parts += [f"`{course['course_code']}` · Canvas course `{course_id}`", ""]
    if course.get("html_url"):
        parts += [f"[Open in Canvas]({course['html_url']})", ""]
    syllabus = course_obj.get("syllabus_body")
    if syllabus:
        body = rewrite_links(
            html_to_markdown(syllabus),
            host=cfg.host,
            page_targets=page_targets,
            file_targets=file_targets,
        )
        parts += ["## Syllabus", "", body.rstrip(), ""]
    parts += [
        "## Contents",
        "",
        "- [Modules](modules.md) — the course structure in reading order",
        f"- {len(page_names)} wiki pages in [`pages/`](pages/)",
        f"- {len(file_names)} files (incl. PDF textbooks) in [`files/`](files/)",
        "",
    ]
    write_text(course_dir / "README.md", "\n".join(parts))

    # modules.md: reading order with local links where we have the content
    lines = [f"# Modules — {course['name']}", ""]
    for module in modules:
        lines += [f"## {module.get('name') or 'Untitled module'}", ""]
        for item in module.get("items") or []:
            lines.append(
                _item_line(
                    item,
                    course_id=course_id,
                    host=cfg.host,
                    page_names=page_names,
                    file_names=file_names,
                )
            )
        lines.append("")
    write_text(course_dir / "modules.md", "\n".join(lines).rstrip() + "\n")

    entry["sync_state"] = status
    if status == "complete":
        entry["synced_at"] = _now()
    return {
        "id": course_id,
        "name": course["name"],
        "slug": slug,
        "pages": len(page_names),
        "files": len(file_names),
        "warnings": warnings,
        "status": status,
    }
