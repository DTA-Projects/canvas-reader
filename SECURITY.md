# Security

## Reporting a vulnerability

Use [private vulnerability reporting](https://github.com/DTA-Projects/canvas-reader/security) when available. If it's unavailable, open an issue titled `security: contact request` asking for a private way to follow up. Leave out the reproduction steps and any identifying details until you have a private channel.

## If you exposed a credential

Revoke an API token under **Approved Integrations**. For a leaked session cookie, sign out of Canvas and use your school's session controls to end the affected session. Contact school support if you can't confirm it ended. Closing a browser tab alone doesn't revoke access.

Replace the credential in your environment or `.env`. Run `canvas whoami` and check the account. If the command exits with code `2`, check for an older credential in the shell environment.

## Before sharing a log

Remove names, school addresses, course IDs, links with query strings, cookies and tokens. Canvas error messages can include details about your account. Use a fictional course when describing what happened.

## Local files

The CLI reads credentials from the environment or `.env`. On Linux and macOS it creates the file with owner-only permissions. Download requests should send credentials only to `CANVAS_HOST`, including when a file redirects to another host.

The repository ignores `.env`, `content/` and PDFs. Check the ignore rules if you use a different folder. Leave `STUDY_REPO` unset unless you intend to publish course Markdown, have permission to do so, and have confirmed the remote is private. The publisher does not verify remote visibility. Each sync—including a single-course or books-only sync—can attempt to publish all cached course Markdown, and all changes in its local publishing checkout are staged. Check the [publishing instructions](README.md#study-materials-private-github-repo) before enabling it. Keep credentials and private notes outside that checkout.
