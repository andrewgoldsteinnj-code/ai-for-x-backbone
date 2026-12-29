# AI for X backbone: rules for Claude Code

Read DECISIONS.md before starting work. Log finished work in PROGRESS.md.

## Rules
- Build fresh. No data, code or client details from any company or college. Public data only, each source listed in `backbone/sources.py` with its license.
- No secrets ever. Never commit keys, tokens or .env files. The Census API key route is not used.
- Plain writing: no em dashes, no filler.
- The core build (`backbone/build.py`, `fetch.py`, `xlsx.py`) uses the standard library only. `backbone/workers.py` may use pandas, pinned in `requirements-workers-lock.txt` (DECISIONS D7). Ask Andrew before adding any other dependency or anything that costs money.
- Every derived number carries its basis: which source, which period, and how many periods or rows it rests on. A suppressed or missing value is None, never zero.
- Never cite stats-aggregator sites (Gitnux, ZipDo, WifiTalents, Worldmetrics). Primary sources only.
- The README says it was built with Claude Code and reviewed by Andrew Goldstein, and lists known limits.
- Small and done beats big. New ideas go in NEXT.md.

## Workflow
- Work on a feature branch and open a draft PR. Never push to main.
- Tests must pass before finishing: `pytest -q`. Tests use tiny made-up inputs and need no network.
- `raw/` and `backbone.sqlite` are never committed. `python -m backbone.fetch` then `python -m backbone.build` recreate them (add `--workers` and `python -m backbone.workers` for the optional pandas step).
- Dev tools: `pip install -r requirements-dev.txt`.
- Before every push or PR, run `scripts/check.sh` and paste its summary block into the PR description. GitHub Actions may be unavailable, so don't rely on it. `scripts/check.sh --install-hook` runs it on every push.
