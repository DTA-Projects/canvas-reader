# canvas-reader

Download a Canvas course and open `modules.md` to follow the same reading order you see in Canvas. Course pages are saved as Markdown. PDFs go in `files/` alongside a `.pdf.txt` text copy when extraction succeeds. Scanned PDFs may contain no searchable text.

Assignments, quizzes and external tools still open in Canvas. If you're going to be offline, check that the readings you need open locally first.

## Before you start

- Python 3.11 or later and [uv](https://docs.astral.sh/uv/getting-started/installation/).
- Access to a Canvas account and a login method your institution permits.
- An internet connection for synchronization and enough local disk space for course PDFs.

Start with **local-only synchronization**. No GitHub repository or OpenCode installation is required. Publishing and AI-assisted reading are optional and should only be enabled after you have a working local copy.

## Install

Open a terminal and run

```sh
uv tool install git+https://github.com/DTA-Projects/canvas-reader
canvas --version
```

If you plan to use the included [OpenCode commands](#using-with-opencode), clone the repository first and run the next steps from its root.

## Download one course

Choose a private folder you'll use for future syncs and open your terminal there. The first command saves your login in `.env` in the current folder and checks your identity against Canvas. Use your institution's HTTPS address. Keep that file private, especially if you use a folder that's already in Git.

If you are copying the example configuration instead, edit [`.env.example`](.env.example) locally as `.env`; never enter real credentials into the tracked example. The CLI can also read a parent directory's `.env`, so use the intended working directory consistently.

```sh
canvas init
```

Enter your school's Canvas address, such as `https://school.instructure.com`. Leave off the course number and everything after the domain.

### Authentication

Use a login method your school permits.

1. **API token**. Choose `1` if you have a personal Canvas access token. You can manage tokens under **Account → Settings → Approved Integrations**.
2. **Browser session**. Choose `2` if you use an existing Canvas session. The prompt expects only the value of `_canvas_session` for your Canvas domain. In Firefox, look under **Storage → Cookies** in the developer tools. In Chrome or Edge, look under **Application → Cookies**. The value is hidden as you type. Prefer an API token when your institution permits it.

Once setup finishes, check the account and find the course ID.

```sh
canvas whoami
canvas list
```

Replace `12345` with an ID from the list.

```sh
canvas sync 12345
canvas status
```

### Verify your first sync

- Check that `canvas whoami` shows the intended account. Its output may include identifying information; keep it private.
- Open `content/courses/` and look for the folder beginning with the course ID. Open `README.md` for the syllabus or `modules.md` for the week's readings.
- Open a downloaded page and, if available, a PDF. Check warnings for material that could not be downloaded. Assignments, quizzes and external tools may still require Canvas.
- Confirm that `canvas status` lists the expected course and local page/PDF counts. This command reads the local manifest and files; it does not refresh the course or test your credentials against Canvas.

Once you have checked the local copy, you are ready to study offline. Continue below only if you need updates, publishing or OpenCode.

## Updating your courses

Run `canvas sync 12345` again from the same folder when the instructor posts new material. The manifest in `content/manifest.json` tracks earlier downloads. A file is skipped only when its name, size, and Canvas modification metadata agree with the local cache; files without modification metadata are downloaded again. A renamed course keeps its original cache folder. To update all active student courses, omit the ID.

| Command | When to use it |
| --- | --- |
| `canvas sync "Organic Chemistry"` | Matches part of a name or code. More than one course can match. |
| `canvas sync --books-only` | Download PDF files only (including handouts). |
| `canvas sync 12345 --force` | Replace a missing or damaged download even if the source hasn't changed. |
| `canvas status` | Check the last sync and local page and PDF counts. |

For scripts, `whoami`, `list`, `sync`, `status` and `publish` accept `--json`. Sync results identify each course as `complete`, `partial` or `failed`. Exit codes are `0` for success, `1` for a partial sync, general error or rate limit, `2` for authentication failure, `3` for a configuration problem, and `130` for interruption. Authentication and rate-limit failures stop the remaining courses; other course failures are reported separately. Completed courses are checkpointed immediately.

`canvas status` works without Canvas credentials and reports the last completed full sync separately from PDF-only refreshes. A failed or interrupted refresh can leave a mixture of old and new files. Do not treat the last successful timestamp or local file counts as proof that a course is current. Removed source files may remain locally for reference; use the current module index and manifest to identify the latest pages.

## Settings

Edit `.env` to change an existing setup. Environment variables take precedence over the file. If both credentials are set, the API token takes priority.

| Setting | Purpose |
| --- | --- |
| `CANVAS_HOST` | Your institution's HTTPS Canvas base URL, without a course path. |
| `CONTENT_DIR` | Change the download folder from `./content`. Relative paths are resolved from the working directory; a custom directory may not be covered by the project's ignore rules. |
| `TEXTBOOKS_DIR` | Point to an existing textbook folder. Run `canvas status` to check the path. |
| `STUDY_REPO` | Configure the destination for [explicit publishing to a private repository](#study-materials-private-github-repo). |

## Study materials (private GitHub repo)

Publishing is optional. `canvas sync` always stays local, even if `STUDY_REPO` is configured.

> [!WARNING]
> Only publish course Markdown if your institution permits remote storage. A private repository is not the same as local-only storage; review the actual generated documents for identifying details and sensitive links.

1. Install Git and the [GitHub CLI](https://cli.github.com/). Run `gh auth login` and configure Git authentication for your private GitHub repository.
2. Set `STUDY_REPO` in `.env` to its HTTPS or SSH GitHub repository URL (without embedded credentials).
3. Complete a full course sync. Preview the exact generated Markdown paths, then publish only after reviewing the files.

```sh
canvas sync 12345
canvas publish 12345 --dry-run
canvas publish 12345
```

Replace `12345` with a cached course ID. To publish every cached course intentionally, use `canvas publish --all --dry-run` followed by `canvas publish --all`. The preview is local and does not verify visibility; the actual publish checks through `gh` that the repository is private before cloning and again before pushing. An unknown, public, or internal destination is rejected.

Only the selected, successfully full-synced courses' recorded pages, syllabus and module index are copied into the remote's `canvas/` subtree. These generated paths can be replaced; keep handwritten notes elsewhere. Other files, PDFs, and unrecorded local Markdown are not staged. Removed pages are not automatically deleted from the remote; remove obsolete material deliberately.

**Upgrading from automatic publishing:** run a new full sync before publishing. The old `content/.study-materials/` checkout and `.study-materials.json` are left untouched. The new publisher uses a disposable checkout, so existing local notes and unpushed commits are not uploaded or discarded. Review and migrate those notes yourself. Older PDFs may still have legacy `.txt` sidecars; current syncs use `.pdf.txt` to avoid collisions with downloaded text files.

A publish failure exits nonzero without changing the local Canvas cache. Correct the reported problem and rerun the explicit publish command.

## Using with OpenCode

```sh
git clone https://github.com/DTA-Projects/canvas-reader.git
cd canvas-reader
```

Complete [the first sync](#download-one-course) here, then start `opencode`. The repository includes `AGENTS.md`, a Canvas skill and a `/sync` command. For a single course, use `canvas sync 12345` directly from the terminal (replace the ID). The included `/sync` command resolves the requested scope first and never publishes. OpenCode may ask permission before running the sync. Try asking which page mentions the midterm and have it link to the source so you can check the answer.

You can search the downloaded files yourself without OpenCode. If you use a hosted model, review what your client sends to the provider before giving it access to course material.

### Migrating from opencode-class-agents

The [older helper](https://github.com/DTA-Projects/opencode-class-agents) queries Canvas when you ask a question. This version reads the last sync, so refresh the course before asking about a changed deadline.

Keep your old setup until you've checked the new downloads. Run `canvas init` in the new folder. If you used a full Cookie header with the old helper, only the `_canvas_session` value belongs in this prompt. To reuse a course prompt, copy it into `.opencode/agents/` and set `mode: subagent` if you want to call it from another agent.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Login rejected or a download returns a login page | Update the expired credential in `.env` and run `canvas whoami` before retrying. |
| `.env` already exists | Edit the file. Use `canvas init --force` only if you want to replace it. |
| Placeholder error | Replace the example values in `.env`. |
| No course matches | Check `canvas list` for an active student enrollment and use its ID. |
| Listing denied | Canvas may hide Files or Pages. Check the warnings for items recovered through modules. |
| Rate limit | Wait a few minutes and repeat the same command. |
| `CERTIFICATE_VERIFY_FAILED` | Ask your institution's IT team for its trusted CA bundle and configuration instructions; do not disable certificate verification. |
| Invalid PDF | Check your login, then sync the course with `--force`. |
| Publish rejected | Verify GitHub CLI login, private repository visibility, and Git access. Run the preview again. |

For a bug report, include the failing endpoint with personal details removed. See [Security](SECURITY.md) for private reports and [Contributing](CONTRIBUTING.md) for the offline test suite.

## License

Original software, including scripts, configuration files and code examples, is licensed under [GNU GPLv3](LICENSE) (`GPL-3.0-only`).

Original documentation, including this README, guides and diagrams, is licensed under [CC BY-SA 4.0](LICENSE-DOCS). Credit [DTA-Projects](https://github.com/DTA-Projects/canvas-reader), link to the license, indicate changes and share adaptations under the same or a compatible license.

This is an unofficial tool, not affiliated with or endorsed by Instructure. Course materials and downloaded content are excluded.
It uses Canvas's public API endpoints. Download course material only for personal, offline study and respect your institution's acceptable-use policy.

Third-party materials retain their own terms. Earlier versions distributed under the [MIT license](https://github.com/DTA-Projects/canvas-reader/blob/6a51aa4f19d143944e20d39e694ace0d1da6e36d/LICENSE) retain those terms.
