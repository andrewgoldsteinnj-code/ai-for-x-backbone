# Next

- **BLS occupation-by-industry matrix** as a cross-check of `occupation_industry` (BLS blocks this machine, so it needs a manual download).
- **Nonemployer Statistics** to count solo owners the Economic Census misses.
- **BTOS AI supplement** employee-use question (Q8) by sector.
- **MCP catalog and new job titles** tables from the old Sheet, if Andrew wants them here.
- **Compare against the old Sheet** once its numbers can be read, and explain any differences.
- **CI** once Actions billing is fixed: `pytest -q` and a gitleaks scan.
- **Four- to six-digit industry detail.**
- **Scan the pandas dependencies with OSV-Scanner in CI** once Actions billing is fixed, as the lab does.
- **Phase out pandas** if wanted (D7): rewrite `backbone/workers.py` with `csv` and dicts and check it against the pandas output.
- **Sector-level fallback for industries with no three-digit data** (construction is the single PUMS code 23).
- **Re-run `backbone.workers`** after each new core build, since it adds to that database.
