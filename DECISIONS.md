# Decisions

## D1: rebuilt from public sources, not from the old workspace (Dec 7, chosen by Andrew)
The earlier backbone code (`occ-backbone/`) was never put on GitHub and could not be supplied. Andrew first chose to upload it, then asked for the repo to be built anyway, so this is a fresh build from the public files. It does not claim to match the old Sheet.

## D2: raw files are fetched, hashed and never committed
`backbone/fetch.py` downloads each file listed in `backbone/sources.py`, only from three Census and O*NET hosts, and writes `raw/SOURCES.json` with URL, version, license, retrieval date, SHA-256 and size. `backbone.build` rebuilds the database from `raw/` every time. The raw files are public but large and versioned elsewhere, so the repo holds the recipe, not the data. A changed hash on a later fetch shows a source changed.

## D3: no composite score in v0.1
The earlier notes had a composite priority score. Any weighting of AI use, ownership and size is a judgment call that would sit inside a single number. v0.1 stores the measures and a view sorted by one of them. A score can be added later with each weight named and explained, per the same rule the Blast Radius Analyzer follows.

## D4: missing means unknown, never zero
Suppressed BTOS cells, withheld Census counts and size classes become NULL. A mean over periods records how many periods it used. A share whose inputs were withheld is NULL, not computed from what is left.

## D5: CBP is NAICS 2017 and is mapped, not assumed
CBP 2023 lists 447110, a code dropped in 2022 NAICS, so it is a 2017-coded file. Joining it to 2022 industries by the three digits alone would put wrong rows under changed codes (retail was renumbered). The build uses the Census 2022-to-2017 concordance at six digits: a 2017 code with one 2022 target moves over whole; a split code is not allocated and is reported in `est_unallocated`. Only the all-operations rows (`lfo` "-") are used, since the other rows split the same establishments by legal form.

## D6: standard library only
`xlsx.py` is a small reader for the sheets of the Census workbooks (zip and XML). It avoids openpyxl or pandas. It reads shared and inline strings and cell values, and ignores formatting. Dates in the BTOS "Collection and Reference Dates" sheet come out as Excel serial numbers and are not used.
