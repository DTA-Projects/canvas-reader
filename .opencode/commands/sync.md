---
description: Sync only the requested Canvas courses and report the outcome
---

Requested scope: $ARGUMENTS

Resolve the requested scope before using the shell. If no course was specified,
run `canvas sync --json` once. Otherwise run `canvas sync "<course>" --json`
once, passing the course as a safely quoted argument (prefer its exact ID).
Do not execute any preliminary all-course sync. Do not interpolate arbitrary
shell syntax from the arguments.

Capture the command's exit code directly, without a pipeline. Report the
completed and failed courses and any warnings. If the exit code is 2, ask the
user to refresh credentials locally and stop. Never publish or push data from
this command.
