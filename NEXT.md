# Next

- **BLS occupation-by-industry matrix** as a cross-check of `occupation_industry` (BLS blocks this machine, so it needs a manual download).
- **Nonemployer Statistics** to count solo owners the Economic Census misses.
- **BTOS AI supplement** employee-use question (Q8) by sector.
- **MCP catalog and new job titles** tables from the old Sheet, if Andrew wants them here.
- **Compare against the old Sheet** once its numbers can be read, and explain any differences.
- **CI** as a first workflow: `pytest -q` and a gitleaks scan.
- **Four- to six-digit industry detail.**
- **Phase out pandas** if wanted (D7): rewrite `backbone/workers.py` with `csv` and dicts and check it against the pandas output.
- **Sector-level fallback for industries with no three-digit data** (construction is the single PUMS code 23).
- **Re-run `backbone.workers`** after each new core build, since it adds to that database.
- **The page on real numbers.** `web/sample.js` is made up. Once a build exists, add a script that writes a few real industry rows (the four numbers and what each rests on) into a file of the same shape, with the build date, and keep the made-up rows for the gaps the real data may not have. It needs the Census and O*NET hosts reachable and the fetch and build steps run first.
- **One source for the scoring rule.** `web/priority.js` is a copy of `percent_ranks()` and `priority()`, held to the Python by tests. Generating the copy from the Python, or running the Python in the browser, would remove the chance of drift, at the cost of a build step or a large dependency.
