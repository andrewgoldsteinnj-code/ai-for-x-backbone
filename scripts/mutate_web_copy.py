"""Deliberate-edit experiment on the browser page (web/, DECISIONS D11).

A comparison that always agrees proves little unless it can fail. This makes one small wrong edit at a time in
a temporary copy of web/ and runs the web tests against that copy. An edit the tests fail on is caught. One they
pass on survived, and has to be listed in EQUIVALENT with the reason it changes nothing a visitor can see, or it
is a gap in the tests.

Before the edits it runs the same tests on an unedited copy. If those fail, nothing after means anything, so it
stops. A catch is a failed comparison, or a copy that stopped working (node exited with an error). Any other
kind of failure in the test run is reported as an error and counts against the run, so a broken test cannot pass
for a catch.

Usage: python3 scripts/mutate_web_copy.py            # run every edit (a few minutes)
       python3 scripts/mutate_web_copy.py --list     # list the edits
       python3 scripts/mutate_web_copy.py NAME ...   # run only these edits
Exits 1 if an edit survived that is not listed as equivalent, a listed one was caught, or an edit no longer
applies. The repo's own web/ is never changed. Needs node and pandas (requirements-workers-lock.txt).
"""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB = ROOT / "web"

# (name, file in web/, text that must occur exactly once in that file, what to put there instead)
EDITS: list[tuple[str, str, str, str]] = [
    # What counts as a number
    ("known-accepts-nan", "priority.js", 'return typeof value === "number" && !Number.isNaN(value);', 'return typeof value === "number";'),
    ("known-accepts-undefined", "priority.js", 'return typeof value === "number" && !Number.isNaN(value);', "return value !== null && !Number.isNaN(value);"),
    # The ranks
    ("rank-wrong-direction-for-ai-use", "priority.js", 'const LOWER_IS_BETTER = "ai_use_pct";', 'const LOWER_IS_BETTER = "small_est_share";'),
    ("rank-directions-swapped", "priority.js", "if (s === LOWER_IS_BETTER ? w > v : w < v) beaten += 1;", "if (s === LOWER_IS_BETTER ? w < v : w > v) beaten += 1;"),
    ("rank-ties-beat-each-other-on-ai-use", "priority.js", "if (s === LOWER_IS_BETTER ? w > v : w < v) beaten += 1;", "if (s === LOWER_IS_BETTER ? w >= v : w < v) beaten += 1;"),
    ("rank-ties-beat-each-other-on-shares", "priority.js", "if (s === LOWER_IS_BETTER ? w > v : w < v) beaten += 1;", "if (s === LOWER_IS_BETTER ? w > v : w <= v) beaten += 1;"),
    ("rank-divides-by-all-who-have-it", "priority.js", "ranks[i][s] = beaten / (have - 1);", "ranks[i][s] = beaten / have;"),
    ("rank-detail-others-off-by-one", "priority.js", "detail[i][s] = { beaten: beaten, others: have - 1 };", "detail[i][s] = { beaten: beaten, others: have };"),
    ("rank-detail-beaten-off-by-one", "priority.js", "detail[i][s] = { beaten: beaten, others: have - 1 };", "detail[i][s] = { beaten: beaten + 1, others: have - 1 };"),
    ("rank-a-lone-value-is-ranked", "priority.js", "if (v === null || have < 2) {", "if (v === null || have < 1) {"),
    ("rank-a-missing-value-is-ranked", "priority.js", "if (v === null || have < 2) {", "if (have < 2) {"),
    ("rank-missing-values-counted-among-others", "priority.js", "if (w === null) continue;", "if (w === null) { beaten += 1; continue; }"),
    # Rounding the score
    ("round-half-goes-up", "priority.js", "return floor % 2 === 0 ? floor : floor + 1;", "return floor + 1;"),
    ("round-half-goes-down", "priority.js", "return floor % 2 === 0 ? floor : floor + 1;", "return floor;"),
    ("round-below-half-goes-up-from-0.4", "priority.js", "if (rest < 0.5) return floor;", "if (rest < 0.4) return floor;"),
    ("round-above-half-goes-down", "priority.js", "if (rest > 0.5) return floor + 1;", "if (rest > 0.5) return floor;"),
    ("score-to-two-decimals", "priority.js", "rint((sum / used) * 1000) / 1000", "rint((sum / used) * 100) / 100"),
    ("score-not-rounded", "priority.js", "rint((sum / used) * 1000) / 1000", "(sum / used)"),
    # The score
    ("score-needs-more-than-three", "priority.js", "used >= MIN_SIGNALS ?", "used > MIN_SIGNALS ?"),
    ("score-needs-only-two", "priority.js", "const MIN_SIGNALS = 3;", "const MIN_SIGNALS = 2;"),
    ("score-divides-by-four", "priority.js", "rint((sum / used) * 1000)", "rint((sum / 4) * 1000)"),
    ("score-counts-missing-numbers-as-used", "priority.js", "if (ranked.ranks[i][s] !== null) {", "if (true) {"),
    ("score-skips-the-last-number", "priority.js", "for (const s of SIGNALS) {\n        if (ranked.ranks[i][s] !== null) {", "for (const s of SIGNALS.slice(0, 3)) {\n        if (ranked.ranks[i][s] !== null) {"),
    # What the page does to the numbers
    ("marks-ignored", "priority.js", 'if ((withhold[row.id] || []).includes(s)) value = null;', "if (false) value = null;"),
    ("one-mark-marks-every-number", "priority.js", '(withhold[row.id] || []).includes(s)', '(withhold[row.id] || []).length > 0'),
    ("missing-counted-as-one-half", "priority.js", 'if (value === null && fill === "zero") value = 0;', 'if (value === null && fill === "zero") value = 0.5;'),
    ("missing-never-counted-as-zero", "priority.js", 'if (value === null && fill === "zero") value = 0;', 'if (value === null && fill === "zero" && false) value = 0;'),
    ("a-real-zero-counts-as-missing", "priority.js", "let value = known(row[s]) ? row[s] : null;", "let value = known(row[s]) && row[s] !== 0 ? row[s] : null;"),
    ("an-unknown-fill-is-accepted", "priority.js", 'if (fill !== "skip" && fill !== "zero") throw new Error("fill must be skip or zero");', "if (false) throw new Error();"),
    ("explore-gives-every-result-the-first-id", "priority.js", "Object.assign({ id: rows[i].id }, result)", "Object.assign({ id: rows[0].id }, result)"),
    # The order and the place
    ("order-puts-no-score-first", "priority.js", "if (x === null) return 1;", "if (x === null) return -1;"),
    ("order-puts-lowest-first", "priority.js", "return y - x || a.i - b.i;", "return x - y || a.i - b.i;"),
    ("order-reverses-ties", "priority.js", "return y - x || a.i - b.i;", "return y - x || b.i - a.i;"),
    ("order-leaves-ties-to-the-sort", "priority.js", "return y - x || a.i - b.i;", "return y - x;"),
    ("order-reverses-the-unscored", "priority.js", "if (x === null && y === null) return a.i - b.i;", "if (x === null && y === null) return b.i - a.i;"),
    ("place-counts-ties-and-itself", "priority.js", "r.priority_score > mine.priority_score", "r.priority_score >= mine.priority_score"),
    ("place-counts-the-unscored", "priority.js", "const scored = results.filter((result) => result.priority_score !== null);", "const scored = results;"),
    ("place-of-an-unscored-industry-is-zero", "priority.js", "mine.priority_score === null ? null :", "mine.priority_score === null ? 0 :"),
    ("missing-count-ignores-marks", "priority.js", 'prepare(rows, { withhold: withhold, fill: "skip" })[i]', 'prepare(rows, { withhold: {}, fill: "skip" })[i]'),
    ("compare-skip-uses-zero", "priority.js", 'skip: standing(explore(rows, { withhold: withhold, fill: "skip" }), id),', 'skip: standing(explore(rows, { withhold: withhold, fill: "zero" }), id),'),
    ("compare-zero-ignores-marks", "priority.js", 'zero: standing(explore(rows, { withhold: withhold, fill: "zero" }), id),', 'zero: standing(explore(rows, { withhold: {}, fill: "zero" }), id),'),
    # What the page shows
    ("page-score-to-two-decimals", "app.js", 'return "Priority score " + result.priority_score.toFixed(3)', 'return "Priority score " + result.priority_score.toFixed(2)'),
    ("page-rank-to-two-decimals", "app.js", 'return "Rank " + rank.toFixed(3)', 'return "Rank " + rank.toFixed(2)'),
    ("page-place-off-by-one", "app.js", '"Place " + stand.place + " of "', '"Place " + (stand.place + 1) + " of "'),
    ("page-beaten-off-by-one", "app.js", '". Beats " + detail.beaten + " of the "', '". Beats " + (detail.beaten + 1) + " of the "'),
    ("page-others-off-by-one", "app.js", '" of the " + detail.others + " other', '" of the " + (detail.others + 1) + " other'),
    ("page-share-shown-as-a-fraction", "app.js", 'Math.round(value * 100) + "%"', 'Math.round(value) + "%"'),
    ("page-ai-use-without-decimal", "app.js", 'value.toFixed(1) + "%"', 'value.toFixed(0) + "%"'),
    ("page-missing-shown-as-zero", "app.js", '"Missing, counted as 0" : "Missing";', '"Missing, counted as 0" : "0%";'),
    ("page-zero-mode-not-labelled", "app.js", 'state.fill === "zero" ? "Missing, counted as 0" : "Missing"', '"Missing"'),
    ("page-marks-not-read", "app.js", "P.SIGNALS.filter((s) => $(MARK_BOX[s]).checked)", "P.SIGNALS.filter(() => false)"),
    ("page-fill-mode-inverted", "app.js", '$("fill-zero").checked ? "zero" : "skip"', '$("fill-zero").checked ? "skip" : "zero"'),
    ("page-marks-kept-when-another-industry-is-picked", "app.js", '$("industry").addEventListener("change", () => { clearMarks(); render(); });', '$("industry").addEventListener("change", () => { render(); });'),
    ("page-reset-keeps-the-marks", "app.js", "      clearMarks();\n      $(\"fill-skip\").checked = true;", "      $(\"fill-skip\").checked = true;"),
    ("page-reset-keeps-zero-mode", "app.js", '$("fill-zero").checked = false;\n      render();', "render();"),
    ("page-selected-row-not-marked", "app.js", 'r.id === selected ? { class: "selected", "aria-current": "true" } : {}', "{}"),
    ("page-opens-on-b", "app.js", 'const FIRST = "A";', 'const FIRST = "B";'),
    ("page-ai-use-direction-text-wrong", "app.js", 'ai_use_pct: "Percent of businesses using AI. Lower ranks higher."', 'ai_use_pct: "Percent of businesses using AI. Higher ranks higher."'),
    ("page-note-shows-the-first-industry", "app.js", '"About this sample: " + row.case + "."', '"About this sample: " + S.industries[0].case + "."'),
    ("page-table-heading-changed", "app.js", '"Numbers used"', '"Numbers"'),
    ("page-thousands-separator-dropped", "app.js", '"From " + count(row.establishments) + " establishments counted."', '"From " + row.establishments + " establishments counted."'),
    ("page-sample-size-shown-without-separator", "app.js", '"From " + count(row.sample_n) + " sampled workers', '"From " + row.sample_n + " sampled workers'),
    ("page-no-score-wording", "app.js", '"no score"', '"none"'),
    ("page-no-place-wording", "app.js", '"none" : String(stand.place)', '"-" : String(stand.place)'),
    ("page-gap-note-inverted", "app.js", "if (missing > 0) {", "if (missing === 0) {"),
    ("page-two-handlings-swapped", "app.js", 'standingText(both.skip) + "."]),\n      el("p", {}, ["Counted as 0: " + standingText(both.zero)', 'standingText(both.zero) + "."]),\n      el("p", {}, ["Counted as 0: " + standingText(both.skip)'),
    ("page-zero-mode-note-dropped", "app.js", 'if (missing && state.fill === "zero") {', 'if (false) {'),
    ("page-marked-note-dropped", "app.js", 'if (marked) return "You marked this as not measured, so the sample value is ignored.";', ""),
    ("page-periods-note-wrong", "app.js", '"Average of the latest " + periods + " survey periods."', '"Average of " + periods + " survey periods."'),
    ("page-industry-text-as-markup", "app.js", "for (const child of children || []) node.append(child);", "for (const child of children || []) node.innerHTML += child;"),
    # The page's own words and what it is allowed to load
    ("html-connections-allowed", "index.html", "connect-src 'none'", "connect-src 'self'"),
    ("html-inline-script", "index.html", '<script src="app.js"></script>', '<script src="app.js"></script><script>var x = 1;</script>'),
    ("html-other-host", "index.html", 'href="https://github.com/andrewgoldsteinnj-code/ai-for-x-backbone"', 'href="https://example.org/ai-for-x-backbone"'),
    ("html-line-for-a-score-changed", "index.html", "With fewer than three it gets no score", "With fewer than two it gets no score"),
    ("html-claims-a-review", "index.html", "Built with Claude Code.", "Built with Claude Code and reviewed by Andrew Goldstein."),
    ("html-opens-with-no-way-of-handling-a-gap", "index.html", 'id="fill-skip" checked>', 'id="fill-skip">'),
    ("html-opens-counting-as-zero", "index.html", 'id="fill-zero">', 'id="fill-zero" checked>'),
    ("html-label-removed", "index.html", '<label for="industry">Sample industry</label>', ""),
    # The sample
    ("sample-missing-ai-use-written-as-zero", "sample.js", "ai_use_pct: null, ai_use_periods: 0, establishments: 17600", "ai_use_pct: 0, ai_use_periods: 0, establishments: 17600"),
    ("sample-k-no-longer-tops-everything", "sample.js", "share_self_employed: 0.30, sample_n: 95", "share_self_employed: 0.20, sample_n: 95"),
    ("sample-an-industry-renamed", "sample.js", '    { id: "L", case: "Only one number"', '    { id: "M", case: "Only one number"'),
]

# Edits that change nothing the page can show, and why.
EQUIVALENT = {
    "order-leaves-ties-to-the-sort": "JavaScript sorts are stable, so equal scores already keep the order they were given in",
}


def apply(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise ValueError(f"expected exactly one match, found {text.count(old)}: {old[:70]!r}")
    return text.replace(old, new)


TESTS = ["tests/test_web_render.py", "tests/test_web_page.py", "tests/test_web_sample.py", "tests/test_web_parity.py"]
PYTEST = [sys.executable, "-m", "pytest", *TESTS, "-x", "-q", "-p", "no:cacheprovider", "--no-header"]
# What a failure looks like when the comparison did its job: an assert (pytest prints a bare assert as "assert"),
# or node dying on the edited copy.
CATCHES = {"AssertionError", "assert", "CalledProcessError", "RuntimeError"}


def run_tests(web_copy: pathlib.Path) -> tuple[int, str]:
    # COLUMNS is wide so pytest does not cut "AssertionError" short in its summary line.
    env = dict(os.environ, BACKBONE_WEB_DIR=str(web_copy), COLUMNS="400")
    done = subprocess.run(PYTEST, cwd=ROOT, env=env, capture_output=True, text=True)
    return done.returncode, done.stdout


def first_failure(output: str) -> tuple[str, str]:
    """(test name, exception type) of the first failure in a pytest -q run, or ("the run failed", "")."""
    found = re.search(r"^(?:FAILED|ERROR) (\S+)(?: - ([\w.]+))?", output, re.M)
    if not found:
        return "the run failed", ""
    kind = (found.group(2) or "").split(".")[-1]  # pytest prints "subprocess.CalledProcessError"
    return found.group(1).split("::")[-1], kind


def control_run() -> bool:
    """The unedited page files must pass, or a failure under an edit says nothing about the edit."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = pathlib.Path(tmp) / "web"
        shutil.copytree(WEB, copy)
        code, output = run_tests(copy)
    if code != 0:
        name, kind = first_failure(output)
        print(f"The control run failed on the unedited copy ({name}, {kind or 'no error type'}). Fix that first.", file=sys.stderr)
    return code == 0


def run_one(name: str, target: str, old: str, new: str) -> tuple[str, str]:
    """("survived" | "caught" | "error", test that failed and how)."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = pathlib.Path(tmp) / "web"
        shutil.copytree(WEB, copy)
        path = copy / target
        path.write_text(apply(path.read_text(encoding="utf-8"), old, new), encoding="utf-8")
        code, output = run_tests(copy)
    if code == 0:
        return "survived", ""
    test, kind = first_failure(output)
    return ("caught" if kind in CATCHES else "error"), f"{test}, {kind or 'no error type'}"


def main(argv: list[str]) -> int:
    names = [e[0] for e in EDITS]
    if len(set(names)) != len(names):
        print("two edits share a name", file=sys.stderr)
        return 2
    if argv == ["--list"]:
        print("\n".join(names))
        return 0
    unknown = [a for a in argv if a not in names]
    if unknown:
        print("no such edit: " + ", ".join(unknown), file=sys.stderr)
        return 2
    chosen = [e for e in EDITS if not argv or e[0] in argv]
    if not control_run():
        return 2
    print("control run on the unedited copy: passed\n")
    caught = survived = 0
    bad = []
    for name, target, old, new in chosen:
        try:
            verdict, by = run_one(name, target, old, new)
        except ValueError as exc:
            print(f"BROKEN    {name}: {exc}")
            bad.append(name)
            continue
        if verdict == "caught":
            caught += 1
            print(f"caught    {name}  ({by})")
            if name in EQUIVALENT:
                bad.append(name)
                print(f"          ... but it is listed as equivalent: {EQUIVALENT[name]}")
        elif verdict == "error":
            bad.append(name)
            print(f"ERROR     {name}  ({by})  <- the test run broke, which is not a catch")
        else:
            survived += 1
            if name in EQUIVALENT:
                print(f"survived  {name}  (equivalent: {EQUIVALENT[name]})")
            else:
                bad.append(name)
                print(f"SURVIVED  {name}  <- a gap in the tests")
        sys.stdout.flush()
    listed = sum(1 for n, *_ in chosen if n in EQUIVALENT and n not in bad)
    print(f"\n{len(chosen)} edits: {caught} caught, {survived} survived ({listed} of them listed as equivalent), {len(bad)} to look at")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
