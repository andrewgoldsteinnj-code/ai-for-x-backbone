# Progress

## Done

### 2026-12-07: optional worker step with pandas
- Recovered the earlier `build.py` and `views.sql` from an earlier chat, then ported its person-file work to `backbone/workers.py` (pandas, optional; D7). Reads the 2024 ACS person file from the zip in chunks: about 20 seconds.
- Adds occupation and industry workers tables, the O*NET-to-PUMS map (992 of 1,016 matched, the same count as the earlier Sheet) and an `industry_priority` table (D8).
- Cross-check against the earlier Sheet's stated figures: school bus drivers 59.9% (60%), crossing guards 48.7% (49%), court reporters 48.0% (48%), farmers 42.8% (43%); truck transportation tops the priority sort.
- Found and fixed: PUMS industry codes with placeholders (22S, 3MS) are not three-digit NAICS; only 88% of workers get a three-digit industry.
- 6 new tests on a tiny made-up person file; 16 pass with pandas, and the pandas file skips itself without it.
- Not done: the tracking CSVs (not recoverable), the OSV scan of the pandas pins.

### 2026-12-07: v0.1 from public sources
- `backbone/fetch.py` downloads 7 public files, checks the host, and records SHA-256, size and retrieval date. `backbone/build.py` rebuilds `backbone.sqlite` in about 5 seconds: 96 industries, 1,016 occupations, 31,821 software rows, 8,189 titles.
- Real-data checks on this build: truck transportation 170,286 establishments, the same as the CBP total for NAICS 484. Of 96 industries, 66 have a BTOS average, 83 have CBP counts and 78 have Economic Census counts.
- Found while building: CBP 2023 is NAICS 2017 (D5) and its legal-form rows double count (only `lfo` "-" is used).
- 10 tests, written on tiny made-up inputs, pass locally.
- Not done: ACS age and self-employment, occupation-to-industry link, CI (see NEXT.md).

### 2026-12-22: README wording
- Replaced the "CI is blocked by billing" wording in README.md and NEXT.md. This repo has no CI workflow yet, and that is the plain reason the dependencies are not scanned. 16 tests pass locally.

## 2026-12-16: portfolio wording cleanup
- Removed billing and chat references from the README limits.

## 2026-12-29: CI and baseline files
- Added `.github/workflows/ci.yml` (tests plus the shared appsec pipeline, pinned), `scripts/check.sh` and `.appsec-check.env`, SECURITY.md, CODEOWNERS, Dependabot config and a PR template, with `tests/test_repo_hygiene.py` (DECISIONS D10).
- The pandas pins are now scanned in CI, so the README limit "Dependencies not scanned yet" and the NEXT item are removed.
- `CLAUDE.md` says to run `scripts/check.sh` before every push or PR.
- No change to the build, sources, tables or results.

## 2026-12-30: browser page for the priority score (D11)
- `web/`: a static page with a JavaScript copy of `percent_ranks()` and `priority()`, 12 made-up industries, and two things the build does not have: marking a number as not measured, and counting a missing number as 0. It opens the way the build handles a gap. No dependency, no request, no storage, strict content security policy.
- `percent_ranks()` is split out of `priority()` in `backbone/workers.py` with no change in what it computes, so the tests can compare the ranks as well as the score. The existing worker tests pass unchanged.
- New tests: the copy against pandas on the samples, generated sets with ties and gaps, exact halves, marks and place; the page script against a stand-in page, checked against the Python; the sample; the page's rules. `scripts/mutate_web_copy.py` runs the deliberate-edit experiment, and `tests/page_run.js` is the stand-in page.
- `/web/` is in CODEOWNERS, and `tests/test_repo_hygiene.py` checks it.
- Deliberate-edit run: 81 wrong edits to the page's files, 80 caught by the tests, 1 survived and is listed as equivalent (equal scores in the sort, which JavaScript keeps in order anyway). `pytest -q`: 183 passed, 27 from before and 156 new.
- Not done: a page on real numbers. The Census and O*NET hosts could not be reached from the build environment (NEXT.md).
