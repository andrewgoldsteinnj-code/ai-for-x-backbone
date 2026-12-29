# Decisions

## D1: rebuilt from public sources, not from the old workspace (Dec 7, chosen by Andrew)
The earlier backbone code (`occ-backbone/`) was never put on GitHub and could not be supplied. Andrew first chose to upload it, then asked for the repo to be built anyway, so this is a fresh build from the public files. It does not claim to match the old Sheet.

## D2: raw files are fetched, hashed and never committed
`backbone/fetch.py` downloads each file listed in `backbone/sources.py`, only from three Census and O*NET hosts, and writes `raw/SOURCES.json` with URL, version, license, retrieval date, SHA-256 and size. `backbone.build` rebuilds the database from `raw/` every time. The raw files are public but large and versioned elsewhere, so the repo holds the recipe, not the data. A changed hash on a later fetch shows a source changed.

## D3: no composite score in the core build
The earlier notes had a composite priority score. Any weighting of AI use, ownership and size is a judgment call that would sit inside a single number. v0.1 stores the measures and a view sorted by one of them. A score can be added later with each weight named and explained, per the same rule the Blast Radius Analyzer follows.

## D4: missing means unknown, never zero
Suppressed BTOS cells, withheld Census counts and size classes become NULL. A mean over periods records how many periods it used. A share whose inputs were withheld is NULL, not computed from what is left.

## D5: CBP is NAICS 2017 and is mapped, not assumed
CBP 2023 lists 447110, a code dropped in 2022 NAICS, so it is a 2017-coded file. Joining it to 2022 industries by the three digits alone would put wrong rows under changed codes (retail was renumbered). The build uses the Census 2022-to-2017 concordance at six digits: a 2017 code with one 2022 target moves over whole; a split code is not allocated and is reported in `est_unallocated`. Only the all-operations rows (`lfo` "-") are used, since the other rows split the same establishments by legal form.

## D6: standard library only
`xlsx.py` is a small reader for the sheets of the Census workbooks (zip and XML). It avoids openpyxl or pandas. It reads shared and inline strings and cell values, and ignores formatting. Dates in the BTOS "Collection and Reference Dates" sheet come out as Excel serial numbers and are not used.

## D7: pandas for the worker step only, optional (Dec 7, chosen by Andrew)
Andrew chose pandas for the age, self-employment and occupation-to-industry work, expects to use it in other projects, and asked for a note that it can be phased out later. It lives in `backbone/workers.py`, a separate step run after the core build. The core build never imports it, so it still works with the standard library alone. pandas is pinned in `requirements-workers-lock.txt` (pandas 3.1.2, BSD-3-Clause, with numpy, python-dateutil and tzdata). It reads only the public ACS files and runs locally. The earlier code also used `openpyxl` for Excel; the core's own small reader makes that unnecessary. To phase it out: the grouping is `groupby` sums over weighted columns, so it can be rewritten in plain Python with `csv` and dicts (about 20 seconds now; expect minutes).

## D8: a priority score, with the rule written out (Dec 7)
The earlier Sheet ranked industries by a score. It is back as the `industry_priority` table because Andrew uses it to pick niches, but as a sorting aid, with D3's concern answered: the rule is equal-weight percentile ranks (0 to 1) of four signals (low AI use, small establishments, older workforce, self-employment), averaged. A missing signal is skipped and `signals_used` says how many the score rests on (D4); fewer than three means no score. The earlier view filled a missing size share with 0.5. That hid the gap, so it is not done here.

## D9: worker tables are built from raw ACS records, with the earlier code's missing-data handling fixed
The earlier `build.py` turned a withheld CBP size class into zero and sent a split NAICS code entirely to one industry. The core build fixes both (D4, D5). The worker step keeps the earlier approach to the person file (employed means ESR 1, 2, 4 or 5; self-employed means COW 6 or 7; age 55 or older; person weight PWGTP). It takes a three-digit industry only from PUMS codes that start with three digits, instead of the first three characters of any code, and reports the share of workers it could place.

## D10: CI, a local check script and the baseline files (Dec 29)
The repo had tests and nothing else: no CI, no local check script, no security policy, code owners, Dependabot config or PR template, so the pandas pins were never scanned. These are copied from ai-vendor-risk and adapted. CI runs `pytest -q` and calls the shared appsec workflow in appsec-pipeline, pinned to a full commit (gitleaks, OSV-Scanner, Semgrep, SBOM). CI installs `requirements-workers-lock.txt` as well as the dev tools, so the worker tests run instead of skipping on a missing pandas, and OSV scans both files. The core build is untouched and still needs no packages. `scripts/check.sh` is the rendered copy from appsec-pipeline, with `.appsec-check.env` for the settings. CODEOWNERS also covers `backbone/`, the code that decides what each number rests on. Dependabot groups pandas with numpy, python-dateutil and tzdata, which are locked together (D7). `tests/test_repo_hygiene.py` checks the pins, the read-only token, CODEOWNERS, Dependabot, the security policy, the check script and the pinned shared pipeline call.
