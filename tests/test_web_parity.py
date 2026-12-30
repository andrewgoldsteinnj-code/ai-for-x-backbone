"""The browser page's copy of the scoring rule against the real one (DECISIONS D11).

The page cannot run Python, so web/priority.js carries a copy of percent_ranks() and priority() from
backbone/workers.py. These tests run the copy with node and the real functions with pandas on the same
industries, and fail on any difference in the ranks, the number of numbers used or the score. They also
hold the page's own what-if handling (a number marked as not measured, a missing number counted as 0), its
place and its sort order to the same reference.

They need node and pandas. In CI a missing node fails a test (tests/test_web_page.py), and the workers lock
installs pandas, so nothing is skipped without anyone noticing.
"""
import json
import random
import subprocess

import pytest

pytest.importorskip("pandas")

import web_support as ws  # noqa: E402

pytestmark = pytest.mark.skipif(ws.NODE is None, reason="node is not installed")

SAMPLE = ws.js_sample()["industries"] if ws.NODE else []


def same(js_result: dict, py_result: dict, where: str) -> list[str]:
    """Differences between one JavaScript answer and one Python answer."""
    bad = []
    if js_result["id"] != py_result["id"]:
        bad.append(f"{where}: id {js_result['id']} vs {py_result['id']}")
    if js_result["signals_used"] != py_result["signals_used"]:
        bad.append(f"{where}: numbers used {js_result['signals_used']} in the copy, {py_result['signals_used']} in Python")
    if js_result["priority_score"] != py_result["priority_score"]:
        bad.append(f"{where}: score {js_result['priority_score']} in the copy, {py_result['priority_score']} in Python")
    for s in ws.SIGNALS:
        if js_result["ranks"][s] != py_result["ranks"][s]:
            bad.append(f"{where}: rank of {s} {js_result['ranks'][s]} in the copy, {py_result['ranks'][s]} in Python")
    return bad


def compare(cases: list[dict]) -> list[str]:
    """cases: {"rows", "withhold", "fill"}. Every difference between the copy and Python, empty if none."""
    js = ws.run_js("explore", [{"rows": c["rows"], "opts": {"withhold": c.get("withhold", {}), "fill": c.get("fill", "skip")}} for c in cases])
    bad = []
    for n, (case, answer) in enumerate(zip(cases, js)):
        reference = ws.python_reference(case["rows"], case.get("withhold"), case.get("fill", "skip"))
        assert len(answer) == len(reference)
        for js_result, py_result in zip(answer, reference):
            bad += same(js_result, py_result, f"case {n} {case.get('fill', 'skip')} {py_result['id']}")
    return bad


def test_the_constants_match_the_build():
    from backbone import workers

    constants = ws.js_constants()
    assert tuple(constants["signals"]) == workers.SIGNALS == ws.SIGNALS
    assert constants["min"] == workers.MIN_SIGNALS


def test_only_real_numbers_count_as_measured():
    """null, a missing key and NaN all mean not measured. A page that treated them as numbers would rank a gap."""
    code = ("const p=require(process.argv[1]);"
            "process.stdout.write(JSON.stringify([0,1.5,-2,null,undefined,NaN,'3',true,[],{}].map((v)=>p.known(v))))")
    done = subprocess.run([ws.NODE, "-e", code, str(ws.WEB / "priority.js")], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == [True, True, True, False, False, False, False, False, False, False]


def test_an_unknown_way_of_handling_a_gap_is_refused():
    job = {"op": "explore", "cases": [{"rows": SAMPLE, "opts": {"fill": "half"}}]}
    done = subprocess.run([ws.NODE, str(ws.WEB / "parity-check.js")], input=json.dumps(job), capture_output=True, text=True)
    assert done.returncode != 0 and "fill must be skip or zero" in done.stderr


def test_the_sample_industries_score_the_same_in_both():
    assert len(SAMPLE) == 12
    assert compare([{"rows": SAMPLE, "fill": "skip"}, {"rows": SAMPLE, "fill": "zero"}]) == []


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_generated_industries_score_the_same_in_both(seed):
    cases = [{"rows": rows, "fill": fill} for rows in ws.make_cases(150, seed) for fill in ("skip", "zero")]
    assert compare(cases) == []


@pytest.mark.parametrize("seed", [10, 11, 12])
def test_marking_numbers_as_not_measured_matches_python_with_those_cells_empty(seed):
    rng = random.Random(seed)
    cases = []
    for rows in ws.make_cases(150, seed):
        withhold = ws.make_withhold(rows, rng)
        for fill in ("skip", "zero"):
            cases.append({"rows": rows, "withhold": withhold, "fill": fill})
    assert compare(cases) == []


@pytest.mark.parametrize("beaten, expected", [(1, 0.062), (3, 0.188)])
def test_a_score_that_falls_exactly_on_a_half_rounds_to_the_even_neighbour(beaten, expected):
    """0.0625 and 0.1875 are three decimals exactly on a half. Python rounds 62.5 to 62 and 187.5 to 188, and a copy
    that rounds halves up or down gets one of the two wrong."""
    rows = ws.tie_rows(beaten)
    reference = ws.python_reference(rows)
    assert reference[0]["priority_score"] == expected, "the case is no longer on a half"
    assert reference[0]["ranks"] == {s: beaten / 16 for s in ws.SIGNALS}
    assert compare([{"rows": rows}]) == []


def test_a_real_zero_is_a_number_and_only_null_is_missing():
    rows = [{"id": "z", "ai_use_pct": 0, "small_est_share": 0, "share_55_plus": 0, "share_self_employed": 0},
            {"id": "n", "ai_use_pct": None, "small_est_share": None, "share_55_plus": None, "share_self_employed": None},
            {"id": "p", "ai_use_pct": 5, "small_est_share": 5, "share_55_plus": 5, "share_self_employed": 5}]
    reference = ws.python_reference(rows)
    assert [r["signals_used"] for r in reference] == [4, 0, 4]
    assert compare([{"rows": rows}]) == []


def test_a_number_only_one_industry_has_is_not_ranked_at_all():
    rows = [{"id": "a", "ai_use_pct": 1, "small_est_share": 1, "share_55_plus": 1, "share_self_employed": 1},
            {"id": "b", "ai_use_pct": None, "small_est_share": 2, "share_55_plus": 2, "share_self_employed": 2},
            {"id": "c", "ai_use_pct": None, "small_est_share": 3, "share_55_plus": 3, "share_self_employed": 3}]
    reference = ws.python_reference(rows)
    assert reference[0]["ranks"]["ai_use_pct"] is None
    assert reference[0]["signals_used"] == 3
    assert compare([{"rows": rows}]) == []


def test_one_industry_alone_gets_no_score():
    rows = [{"id": "solo", "ai_use_pct": 1, "small_est_share": 1, "share_55_plus": 1, "share_self_employed": 1}]
    assert ws.python_reference(rows)[0]["priority_score"] is None
    assert compare([{"rows": rows}]) == []


def test_the_counts_behind_each_rank_agree_with_the_rank():
    """The page says "beats 8 of the 9 others". Those two numbers divide to the rank, and the 9 is how many
    other industries have the number."""
    cases = ws.make_cases(120, 77)
    js = ws.run_js("explore", [{"rows": rows, "opts": {}} for rows in cases])
    for rows, answer in zip(cases, js):
        reference = ws.python_reference(rows)
        for js_result, py_result in zip(answer, reference):
            for s in ws.SIGNALS:
                detail = js_result["detail"][s]
                rank = py_result["ranks"][s]
                if rank is None:
                    assert detail is None
                else:
                    assert detail["others"] == py_result["have"][s] - 1
                    assert detail["beaten"] / detail["others"] == rank


@pytest.mark.parametrize("seed", [20, 21])
def test_place_and_the_two_ways_of_handling_a_gap_match_python(seed):
    rng = random.Random(seed)
    cases = []
    for rows in ws.make_cases(80, seed):
        cases.append({"rows": rows, "id": rng.choice(rows)["id"], "withhold": {}})
        withhold = ws.make_withhold(rows, rng)
        cases.append({"rows": rows, "id": rng.choice(rows)["id"], "withhold": withhold})
    js = ws.run_js("compare", cases)
    for case, answer in zip(cases, js):
        skip = ws.python_standing(ws.python_reference(case["rows"], case["withhold"], "skip"), case["id"])
        zero = ws.python_standing(ws.python_reference(case["rows"], case["withhold"], "zero"), case["id"])
        assert answer == {"skip": skip, "zero": zero}, case


@pytest.mark.parametrize("seed", [30, 31])
def test_how_many_numbers_are_missing_matches_python(seed):
    rng = random.Random(seed)
    cases = []
    for rows in ws.make_cases(80, seed):
        cases.append({"rows": rows, "id": rng.choice(rows)["id"], "withhold": ws.make_withhold(rows, rng)})
    js = ws.run_js("missing", cases)
    assert js == [ws.python_missing(c["rows"], c["id"], c["withhold"]) for c in cases]


def test_the_sort_order_puts_no_score_last_and_keeps_ties_in_the_order_given():
    cases = []
    for rows in ws.make_cases(120, 55):
        cases.append({"results": ws.python_reference(rows)})
        cases.append({"results": ws.python_reference(rows, fill="zero")})
    js = ws.run_js("order", cases)
    assert js == [ws.python_order(c["results"]) for c in cases]


def test_the_sample_sorts_the_way_the_page_text_says():
    """K tops every number and the two with fewer than three numbers come last. These are the claims in sample.js."""
    reference = ws.python_reference(SAMPLE)
    order = ws.python_order(reference)
    assert order[0] == "K" and set(order[-2:]) == {"H", "L"}
    assert {r["id"] for r in reference if r["priority_score"] is None} == {"H", "L"}
    # Counted as 0, every industry gets a score, including the two that rest on almost nothing.
    zeroed = ws.python_reference(SAMPLE, fill="zero")
    assert all(r["priority_score"] is not None for r in zeroed)
