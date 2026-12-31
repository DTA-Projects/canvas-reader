"""Content conversion: Canvas HTML → Markdown, and PDF → extractable text."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from markdownify import markdownify as _markdownify
from pypdf import PdfReader

from .store import write_text


def html_to_markdown(html: str) -> str:
    """Turn a Canvas HTML fragment into clean Markdown with LF endings."""
    if not html or not html.strip():
        return ""
    text = _markdownify(html, heading_style="ATX", bullets="-")
    text = text.replace("\xa0", " ")  # &nbsp;
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def rewrite_links(
    text: str,
    *,
    host: str,
    page_targets: dict[str, str],
    file_targets: dict[int, str],
) -> str:
    """Point Canvas links at the local files that were just written.

    page_targets: "/courses/1/pages/week-1" -> "week-1.md"  (caller sets the dir prefix)
    file_targets: 42 -> "../files/notes.pdf"                (caller sets the dir prefix)

    Links that don't match (assignments, external tools, ...) stay absolute so
    they still open Canvas in a browser.
    """

    def rewrite(match: re.Match[str]) -> str:
        target = match[1]
        if not target or (not target.startswith(("/", "https://", "http://"))):
            return match[0]
        try:
            parsed = urlsplit(urljoin(host + "/", target))
            origin = urlsplit(host)
        except ValueError:
            return match[0]
        if (parsed.scheme, parsed.netloc) != (origin.scheme, origin.netloc):
            return match[0]
        local = page_targets.get(parsed.path)
        if local is None:
            file_match = re.fullmatch(r"(?:/courses/\d+)?/files/(\d+)(?:/[^?#]*)?", parsed.path)
            if file_match:
                local = file_targets.get(int(file_match[1]))
        if local:
            return "](" + local + ("#" + parsed.fragment if parsed.fragment else "")
        # Keep unmatched root-relative Canvas destinations usable online.
        return "](" + urljoin(host + "/", target) if target.startswith("/") else match[0]

    return re.sub(r"\]\(([^\s)]+)", rewrite, text)


def extract_pdf_text(pdf: Path) -> Path | None:
    """Write a .txt sidecar next to a PDF so grep/full-text search can see it.

    Returns None (and leaves sync running) if extraction fails — the PDF itself
    is still readable with the agent's `read` tool.
    """
    try:
        reader = PdfReader(pdf)
        parts = [(page.extract_text() or "") for page in reader.pages]
        text = "\n\n".join(part for part in parts if part)
        sidecar = pdf.with_suffix(".pdf.txt")
        write_text(sidecar, text)
        return sidecar
    except Exception:  # corrupt or exotic PDFs must not kill a sync
        return None
