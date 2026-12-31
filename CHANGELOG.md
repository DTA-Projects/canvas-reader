# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/); versioning: [SemVer](https://semver.org/).

## [Unreleased]

### Changed

- Sync is local-only. Publish generated Markdown explicitly with `canvas publish <id>`
  or `canvas publish --all` after previewing with `--dry-run`. Actual publishing
  verifies private GitHub visibility with `gh`, uses a disposable checkout, stages
  only manifest-backed Markdown and fails nonzero on errors. Old checkouts and
  remote files are not automatically removed.
- Full sync checkpoints each course and reports complete, partial or failed results.
  PDF-only refresh timestamps are tracked separately; local status no longer requires
  credentials. Existing course folders survive renames.
- File reuse requires modification metadata and local size consistency; pages compare
  freshly rendered content. PDF sidecars use `.pdf.txt` and extraction failures are
  reported.
- Extracted synchronization orchestration from the CLI. CI uses the locked dependency
  set and read-only repository permissions.

### Fixed

- Require HTTPS and same-origin API pagination/redirects; reject downgrade downloads
  and pagination cycles. Hide session input and validate entered credentials before saving.
- OpenCode resolves the requested sync scope before running any command and preserves
  the actual exit code. Agent publishing is no longer permitted by the project settings.
- Correct syllabus page paths and reject incomplete downloads before replacing files.

## [0.1.0] — 2026-10-04

### Added

- `canvas init` — interactive setup writing a protected `.env` (token or session cookie)
- `canvas sync` — incremental course sync: wiki pages → Markdown with rewritten
  local links, PDFs verified by magic bytes, `.txt` sidecars for grep, module
  reading order, syllabus into `README.md`
- **Graceful degradation for restricted courses:** when a school hides the Files
  or Pages navigation tab (403 on the listings), sync falls back to module items,
  single-object fetches, and `/files/<id>` links scraped from syllabi and pages —
  reported as `⚠` warnings instead of aborting
- **`TEXTBOOKS_DIR` setting:** point `.env` at a shared textbook folder
  (e.g. `Z:\Textbooks`, `/mnt/z/Textbooks` under WSL); `canvas status` prints it and
  the skill/AGENTS.md tell agents to prefer those PDFs
- **Module due dates:** `include[]=items&content_details` on the modules fetch, so
  `modules.md` renders each assignment/quiz item's `due_at` as
  `— due Oct 5, 2026 5:00 PM CDT` (local timezone); one index request replaces the
  old per-module item fetches
- **Auto-publish to a private study repo:** with `STUDY_REPO` set, every sync
  copies each course's Markdown into the repo's `canvas/<course>/` folders,
  commits, and pushes — files the tool didn't publish (your handwritten notes in
  those folders) are never touched, tracked via a published-file record; PDFs are
  never pushed; git failures warn without failing the sync
- `canvas whoami` / `canvas list` / `canvas status` with `--json` output and
  documented exit codes (0/1/2/3)
- Network layer: Link-header pagination, rate-limit classification
  (403/429 "Rate Limit Exceeded" vs auth errors), exponential backoff,
  cross-host credential isolation, manual redirect handling for downloads,
  failing endpoint named in every error message
- OpenCode integration: repo-shipped skill, `/sync` command, `AGENTS.md`,
  least-privilege `opencode.json` permissions
- CI matrix: Linux / Windows / macOS × Python 3.11 / 3.14, offline tests
- Docs: README (auth, migration from `opencode-class-agents`, troubleshooting),
  CONTRIBUTING, SECURITY

### Fixed

- `.env` discovery: `find_dotenv(usecwd=True)` — plain `load_dotenv()` walks from
  site-packages, so a tool-installed `canvas` never saw the project's `.env`
- Unreachable `CANVAS_HOST` printed a raw traceback; now a friendly error (exit 1)
- Cookie auth could send credentials to `school.instructure.com.evil.example`
  (prefix match); now an exact origin boundary check
