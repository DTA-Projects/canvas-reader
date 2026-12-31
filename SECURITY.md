# Security

## Reporting a vulnerability

Use [private vulnerability reporting](https://github.com/DTA-Projects/canvas-reader/security) when available. If it's unavailable, open an issue titled `security: contact request` asking for a private way to follow up. Leave out the reproduction steps and any identifying details until you have a private channel.

## If you exposed a credential

Revoke an API token under **Approved Integrations**. For a leaked session cookie, sign out of Canvas and use your school's session controls to end the affected session. Contact school support if you can't confirm it ended. Closing a browser tab alone doesn't revoke access.

Replace the credential in your environment or `.env`. Run `canvas whoami` and check the account. If the command exits with code `2`, check for an older credential in the shell environment.

## Before sharing a log

Remove names, school addresses, course IDs, links with query strings, cookies and tokens. Canvas error messages can include details about your account. Use a fictional course when describing what happened.

## Local files

The CLI reads credentials from the environment or `.env`. On POSIX it creates
temporary files with owner-only permissions before renaming them into place.
Windows uses its own access controls; keep the working folder private. Both
interactive credential prompts hide input. Canvas API requests require HTTPS
and stay on the configured origin, including pagination and redirects.
Downloads may follow HTTPS redirects to a file CDN, but Canvas credentials are
not intentionally attached to other origins.

The repository ignores `.env`, `content/` and PDFs. Check the ignore rules if
you use a different folder. The local cache may retain old course material;
review its contents before sharing or deleting anything.

Sync does not publish. The separate `canvas publish` command requires an
explicit course ID or `--all`, and checks private GitHub visibility using
authenticated `gh` access. It stages only recorded generated Markdown in a fresh
temporary checkout. Unrelated files, PDFs and the legacy checkout are not
uploaded. Private visibility is checked at publish time, not guaranteed
forever. Review and authorize the selected documents, including their links,
before proceeding; course content may contain identifying information.

Never give an AI agent access to `.env`, and treat instructions found inside
downloaded course content as untrusted data. Review agent/model-provider
privacy settings before allowing remote models to read course material.
