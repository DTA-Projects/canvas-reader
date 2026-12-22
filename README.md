# canvas-reader

Download a Canvas course and open `modules.md` to follow the same reading order you see in Canvas. Course pages are saved as Markdown. PDFs go in `files/` alongside a plain text copy you can search.

Assignments, quizzes and external tools still open in Canvas. If you're going to be offline, check that the readings you need open locally first.

## Install

You'll need Python 3.11 or later and [uv](https://docs.astral.sh/uv/getting-started/installation/). Open a terminal and run

```sh
uv tool install git+https://github.com/DTA-Projects/canvas-reader
canvas --version
```

If you plan to use the included [OpenCode commands](#using-with-opencode), clone the repository first and run the next steps from its root.

## Download one course

Choose a folder you'll use for future syncs. The first command saves your login in `.env` in the current folder. Keep that file private, especially if you use a folder that's already in Git.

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

Open `content/courses/` and look for the folder that starts with your course ID. Start with `README.md` for the syllabus or `modules.md` for the week's readings. If a link takes you back to Canvas, check the sync warnings to see whether Canvas allowed the download.

## Updating your courses

Run `canvas sync 12345` again from the same folder when the instructor posts new material. The manifest in `content/manifest.json` tracks earlier downloads. To update all active student courses, omit the ID.

| Command | When to use it |
| --- | --- |
| `canvas sync "Organic Chemistry"` | Matches part of a name or code. More than one course can match. |
| `canvas sync --books-only` | Download just the PDF textbooks. |
| `canvas sync 12345 --force` | Replace a missing or damaged download even if the source hasn't changed. |
| `canvas status` | Check the last sync and local page and PDF counts. |

For scripts, `whoami`, `list`, `sync` and `status` accept `--json`. Exit codes are `0` for success, `1` for a general error or rate limit, `2` for authentication failure and `3` for a configuration problem.

## Settings

Edit `.env` to change an existing setup. Environment variables take precedence over the file. If both credentials are set, the API token takes priority.

| Setting | Purpose |
| --- | --- |
| `CONTENT_DIR` | Change the download folder from `./content`. |
| `TEXTBOOKS_DIR` | Point to an existing textbook folder. Run `canvas status` to check the path. |
| `STUDY_REPO` | Enable [publishing to a private repository](#study-materials-private-github-repo). |

## Study materials (private GitHub repo)

Leave `STUDY_REPO` unset to keep the sync local. Setting it to a private Git remote makes each sync attempt to publish course Markdown. Check that you have permission to share that material before enabling this.

Set up Git authentication first. The working copy lives in `content/.study-materials/`. Under `canvas/`, each course has its own folder with the syllabus, module list and pages. PDFs stay in the download folder.

Put your own notes in a separate file such as `Exam review.md`. The next sync can overwrite generated pages or remove them if they're gone from Canvas. The publisher tracks the files it manages in `.study-materials.json`.

If you see `publish failed`, check the local course folder first. A Git error can leave your local copy up to date while the remote is still missing the changes.

## Using with OpenCode

```sh
git clone https://github.com/DTA-Projects/canvas-reader.git
cd canvas-reader
```

Complete [the first sync](#download-one-course) here, then start `opencode`. The repository includes `AGENTS.md`, a Canvas skill and a `/sync` command. Try asking which page mentions the midterm and have it link to the source so you can check the answer.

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
| `CERTIFICATE_VERIFY_FAILED` | If your school uses a proxy, ask IT for its CA bundle and set `SSL_CERT_FILE` to that file. |
| Invalid PDF | Check your login, then sync the course with `--force`. |

For a bug report, include the failing endpoint with personal details removed. See [Security](SECURITY.md) for private reports and [Contributing](CONTRIBUTING.md) for the offline test suite.

## License

Original software, including scripts, configuration files and code examples, is licensed under [GNU GPLv3](LICENSE) (`GPL-3.0-only`).

Original documentation, including this README, guides and diagrams, is licensed under [CC BY-SA 4.0](LICENSE-DOCS). Credit [DTA-Projects](https://github.com/DTA-Projects/canvas-reader), link to the license, indicate changes and share adaptations under the same or a compatible license.

This is an unofficial tool, not affiliated with or endorsed by Instructure. Course materials and downloaded content are excluded.
It uses Canvas's public API endpoints. Download course material only for personal, offline study and respect your institution's acceptable-use policy.

Third-party materials retain their own terms. Earlier versions distributed under the [MIT license](https://github.com/DTA-Projects/canvas-reader/blob/6a51aa4f19d143944e20d39e694ace0d1da6e36d/LICENSE) retain those terms.
