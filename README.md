# canvas-reader

Download a Canvas course and open `modules.md` to follow the same reading order you see in Canvas. Course pages are saved as Markdown. PDFs go in `files/` alongside a plain text copy you can search.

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
2. **Browser session**. Choose `2` if you use an existing Canvas session. The prompt expects only the value of `_canvas_session` for your Canvas domain. In Firefox, look under **Storage → Cookies** in the developer tools. In Chrome or Edge, look under **Application → Cookies**. The value is visible as you type.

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

Run `canvas sync 12345` again from the same folder when the instructor posts new material. The manifest in `content/manifest.json` tracks earlier downloads. To update all active student courses, omit the ID.

| Command | When to use it |
| --- | --- |
| `canvas sync "Organic Chemistry"` | Matches part of a name or code. More than one course can match. |
| `canvas sync --books-only` | Download just the PDF textbooks. |
| `canvas sync 12345 --force` | Replace a missing or damaged download even if the source hasn't changed. |
| `canvas status` | Check the last sync and local page and PDF counts. |

For scripts, `whoami`, `list`, `sync` and `status` accept `--json`. Exit codes are `0` for success, `1` for a general error or rate limit, `2` for authentication failure and `3` for a configuration problem. An optional publishing failure is reported as a warning and may still return `0`; check the output separately before assuming the remote is current.

## Settings

Edit `.env` to change an existing setup. Environment variables take precedence over the file. If both credentials are set, the API token takes priority.

| Setting | Purpose |
| --- | --- |
| `CANVAS_HOST` | Your institution's HTTPS Canvas base URL, without a course path. |
| `CONTENT_DIR` | Change the download folder from `./content`. Relative paths are resolved from the working directory; a custom directory may not be covered by the project's ignore rules. |
| `TEXTBOOKS_DIR` | Point to an existing textbook folder. Run `canvas status` to check the path. |
| `STUDY_REPO` | Enable [publishing to a private repository](#study-materials-private-github-repo). |

## Study materials (private GitHub repo)

> [!WARNING]
> Publishing is optional. Leave `STUDY_REPO` unset unless you have permission to store the course Markdown remotely. The CLI accepts a Git remote without verifying that it is private. Verify the destination yourself before enabling this option.

Set up Git authentication and check the intended remote and its visibility. The working copy lives in `content/.study-materials/`. Under its `canvas/` directory, each course has its own syllabus, module list and pages. This feature copies Markdown, not the downloaded PDF files.

Every successful sync attempts to publish Markdown from **all courses currently cached locally**, even if you selected just one course or used `--books-only`. The publisher stages all changes in its working copy, so do not use that directory as a general-purpose Git checkout or store secrets there. Keep handwritten notes in a separate, intentionally managed location. The next sync can overwrite generated pages or remove files tracked by its local `.study-materials.json` record. Review the scope and your institution's rules before enabling remote publishing.

If you see `publish failed`, check the local course folder first. A Git error can leave your local copy up to date while the remote is still missing the changes.

## Using with OpenCode

```sh
git clone https://github.com/DTA-Projects/canvas-reader.git
cd canvas-reader
```

Complete [the first sync](#download-one-course) here, then start `opencode`. The repository includes `AGENTS.md`, a Canvas skill and a `/sync` command. For a single course, use `canvas sync 12345` directly from the terminal (replace the ID). The included OpenCode command currently runs an all-course sync before handling an optional course argument, so do not use it for a restricted sync. Try asking which page mentions the midterm and have it link to the source so you can check the answer.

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

For a bug report, include the failing endpoint with personal details removed. See [Security](SECURITY.md) for private reports and [Contributing](CONTRIBUTING.md) for the offline test suite.

## License

Original software, including scripts, configuration files and code examples, is licensed under [GNU GPLv3](LICENSE) (`GPL-3.0-only`).

Original documentation, including this README, guides and diagrams, is licensed under [CC BY-SA 4.0](LICENSE-DOCS). Credit [DTA-Projects](https://github.com/DTA-Projects/canvas-reader), link to the license, indicate changes and share adaptations under the same or a compatible license.

This is an unofficial tool, not affiliated with or endorsed by Instructure. Course materials and downloaded content are excluded.
It uses Canvas's public API endpoints. Download course material only for personal, offline study and respect your institution's acceptable-use policy.

Third-party materials retain their own terms. Earlier versions distributed under the [MIT license](https://github.com/DTA-Projects/canvas-reader/blob/6a51aa4f19d143944e20d39e694ace0d1da6e36d/LICENSE) retain those terms.
