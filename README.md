# AI for X backbone

A small, reproducible database of public US data for one question: which industries and occupations are using AI least, and who owns the businesses in them? It is the research base for picking niches to build AI or MCP tools for.

It downloads public files, records where each came from, and rebuilds a SQLite database from them. Nothing is copied by hand.

## What is in it

| Table or view | What it holds | Source |
|---|---|---|
| `industries` | 96 three-digit NAICS 2022 industries with AI use, small-establishment share, single-unit-firm share and top-4 revenue share | Census BTOS, County Business Patterns 2023, 2022 Economic Census |
| `occupations`, `occupation_software`, `occupation_titles` | 1,016 O*NET occupations, 31,821 software examples, 8,189 reported job titles | O*NET 31.0 |
| `industry_low_ai_use` (view) | Industries by lowest AI use, only where the BTOS average rests on 2 or 3 periods | built from the above |
| `occupation_software_count` (view) | Software examples per occupation | built from the above |
| `occupation_workers`, `occupation_industry`, `industry_workers`, `occupation_pums_map`, `pums_occupation_label` | Optional (needs pandas): workers, share 55+, share self-employed, mean age and sample size by occupation and by industry, and which industries each occupation works in | ACS 2024 1-year person file (PUMS) |
| `industry_priority` | Optional: industries sorted by an equal-weight mix of four percentile ranks. A sorting aid, not a measurement | built from the above |
| `sources` | URL, version, license, retrieval date, SHA-256 and size of every raw file | `raw/SOURCES.json` |
| `review_status` | Your own notes, read from `tracking/review_status.csv` and never overwritten | you |

The core database has no combined score: ranking by one number hides judgment calls (DECISIONS D3). The optional `industry_priority` table has one, with its rule written out and every input kept beside it (DECISIONS D8).

## Run it

Python 3.10 or newer. The core build needs no packages.

```bash
python -m backbone.fetch     # downloads about 25 MB into raw/ and records SHA-256 hashes
python -m backbone.build     # about 5 seconds, writes backbone.sqlite
```

Optional step for the worker tables and the priority sort. It needs Python 3.11 or newer and pandas, pinned in `requirements-workers-lock.txt`:

```bash
pip install -r requirements-workers-lock.txt
python -m backbone.fetch --workers   # about 600 MB
python -m backbone.workers           # about 20 seconds, adds tables to backbone.sqlite
```

pandas is used only here and can be phased out later (DECISIONS D7). Then, for example:

```sql
SELECT naics3, title, ai_use_pct, ai_use_periods, establishments, small_est_share, single_unit_share
FROM industry_low_ai_use LIMIT 10;
```

Tests: `pip install -r requirements-dev.txt && pytest -q`. They use tiny made-up inputs and need no network. The pandas tests skip themselves if pandas isn't installed.

## First look (built 2026-12-06, BTOS periods 202622 to 202624)

Lowest recent AI use among industries with a solid average: gasoline stations and fuel dealers (5.0%), truck transportation (8.0%), food and beverage retailers (8.9%), support activities for transportation (13.0%), repair and maintenance (13.1%). Treat these as leads to check, not findings. These are one build's numbers and they move with each BTOS release.

With the worker step: truck transportation tops `industry_priority` (AI use 8.0%, 88% of establishments under 20 employees, 29% of workers 55 or older, 22% self-employed). Oldest large occupations by share 55 or older: school bus drivers 59.9%, crossing guards 48.7%, court reporters 48.0%, farmers and ranchers 42.8%. These match the figures the earlier Sheet reported (60%, 49%, 48%, 43%), a useful check that the rebuild agrees with it.

## Try the priority score in a browser

`web/` is a page that shows how the priority score is worked out (DECISIONS D8, D11). You pick one made-up industry, see its four numbers, their ranks and its score, then mark a number as not measured, or count every missing number as 0, to see what the build avoids. It runs a JavaScript copy of the ranking and averaging in `backbone/workers.py`, makes no requests, and every industry on it is made up. The copy is held to the Python by tests that run both on the same industries and compare the ranks, the number of numbers used and the score exactly, and by a script that edits the copy wrongly on purpose to see whether the tests notice. [web/README.md](web/README.md) has the files, those results and where the copy differs from the Python.

## Known limits

- **BTOS** asks whether a business used AI "in any of its business functions" in the last two weeks. It is a sample survey. Many subsector cells are suppressed, so the average covers 0 to 3 periods and `ai_use_periods` says which. Its rates are lower than vendor and trade surveys, which sample differently. The files now word the question as "Super Intelligence or SI (formerly AI)"; the data is the same series.
- **County Business Patterns 2023 is still coded in NAICS 2017**, the other sources in 2022. The build maps it through the Census concordance. A 2017 code that splits into several 2022 codes can't be divided, so those establishments are left out and counted in `est_unallocated` (large for food and beverage retailers). Gasoline stations' small-establishment share is empty because a size class was withheld.
- **Economic Census** figures cover employer firms only (as the table reads; not checked against the Census documentation). Farms, forestry and fishing have no rows, and self-employed owners with no employees are not counted.
- **Industries are three-digit only.** Four- to six-digit detail is not loaded.
- **Worker tables (optional step).** PUMS groups some occupations (for example 1110XX), so every O*NET occupation in a group shows the group's numbers; `pums_match` says exact, grouped or none (24 of 1,016 O*NET occupations match none). Small samples are noisy: check `sample_n`. PUMS industry codes mix digits with placeholders (22S, 3MS) and construction is the single code 23, so only 88% of workers get a three-digit industry, and construction has none. Occupations are linked to industries only through these person records.
- **`industry_priority`** averages whatever signals an industry has (at least three of four) and shows `signals_used`. Industries missing a signal, like gas stations without a size share, are scored on fewer.
- **Checked against the earlier Sheet only in part.** The four occupation shares above agree. Industry and occupation counts, and the tracking tabs (review status, MCP catalog, new titles), were not compared or ported: their CSVs weren't recoverable.
- **The browser page runs a copy of the scoring rule, not the build.** It is JavaScript beside the Python, kept honest by tests and not by sharing code. It uses 12 made-up industries, so it says nothing about the real table, and its marks and count-as-0 switch are a what-if that the build does not have (D11).
- The core build was written fresh from the public files. The worker step is a port of an earlier `build.py`, with its handling of missing data fixed.

## Built with Claude Code

Built with Claude Code and reviewed by Andrew Goldstein.

## License

MIT for the code. The data keeps its own licenses, listed in `backbone/sources.py` and the `sources` table: O*NET is CC BY 4.0 and the Census files are US government public domain.
