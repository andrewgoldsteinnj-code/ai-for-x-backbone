# Security

This repo holds a build recipe, a small standard-library build, an optional pandas step and tests. The build downloads public Census and O*NET files from three hosts, checks and records their hashes, and never commits them (DECISIONS D2). It holds no credentials and calls no API that needs a key.

## Reporting a problem
Please don't open a public issue for a security problem. Use GitHub's "Report a vulnerability" button on the Security tab. If the button isn't there, open an issue that says only that you have a security report, with no details, and the owner will reply with a way to send it.

A wrong number or a wrong source is a data bug, not a security report: open a normal issue with the table, the value and the source file.

## What CI blocks
The scans run from the shared [appsec-pipeline](https://github.com/andrewgoldsteinnj-code/appsec-pipeline) workflow, pinned to a commit (DECISIONS D10). `scripts/check.sh` runs the same stages on a developer machine.
- A secret in any commit (gitleaks, full history).
- A high or critical finding with a fixed release in `requirements-dev.txt` or `requirements-workers-lock.txt` (OSV-Scanner).
- A Semgrep finding rated ERROR, HIGH or CRITICAL, or a Semgrep scan that fails.
- A failed test (pytest).

## Adding a dependency
Ask Andrew first (CLAUDE.md). The core build stays standard library only. pandas is allowed in the optional worker step only (DECISIONS D7), pinned in `requirements-workers-lock.txt`.
