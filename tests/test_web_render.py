"""What the page script writes, against the real Python (web/app.js, DECISIONS D11).

tests/page_run.js runs priority.js, sample.js and app.js against a stand-in for the page and reads the elements the
script fills in. Every number the page shows is then checked against what backbone.workers works out for the same
industries: the score, the place, each rank and the sort order, with each missing number skipped and counted as 0,
and with numbers marked as not measured.
"""
import json

import pytest

pytest.importorskip("pandas")

import web_support as ws  # noqa: E402

pytestmark = pytest.mark.skipif(ws.NODE is None, reason="node is not installed")

SAMPLE = ws.js_sample()["industries"] if ws.NODE else []
IDS = [r["id"] for r in SAMPLE]
NAMES = ["AI use", "Small establishments", "Workers 55 or older", "Self-employed workers"]
MARK_BOX = {"ai_use_pct": "w-ai-use", "small_est_share": "w-small", "share_55_plus": "w-older", "share_self_employed": "w-self"}
READ = ["industry", "industry-note", "signals", "score", "place", "compare", "ranking"]


def cards(signals: dict) -> list[list[str]]:
    """One list per number: name, meaning, value, rank line, basis line."""
    return [[ws.text_of(span) for span in li["kids"]] for li in signals["kids"]]


def table(ranking: dict) -> list[dict]:
    rows = ws.find_all(ranking, "tr")[1:]
    return [{"cells": [ws.text_of(cell) for cell in r["kids"]], "cls": r["cls"], "attrs": r["attrs"]} for r in rows]


def pick(id, fill="skip", marks=()):
    """The steps that choose an industry, a way of handling a gap and some marks, in the order a visitor would."""
    steps = [{"set": [["industry", "value", id]], "fire": [["industry", "change"]]}]
    for s in marks:
        steps.append({"set": [[MARK_BOX[s], "checked", True]], "fire": [[MARK_BOX[s], "change"]]})
    if fill == "zero":
        steps.append({"set": [["fill-skip", "checked", False], ["fill-zero", "checked", True]], "fire": [["fill-zero", "change"]]})
    steps[-1]["read"] = READ
    return steps


def expected_value(s, v):
    return f"{v:.1f}%" if s == "ai_use_pct" else f"{round(v * 100)}%"


def check_state(read: dict, id: str, fill: str, withhold: dict) -> None:
    """Everything the page shows for one industry, one handling of gaps and some marks, against Python."""
    reference = ws.python_reference(SAMPLE, withhold, fill)
    mine = next(r for r in reference if r["id"] == id)
    row = next(r for r in SAMPLE if r["id"] == id)
    marked = withhold.get(id, [])

    # the score line
    score = ws.text_of(read["score"])
    used = mine["signals_used"]
    if mine["priority_score"] is None:
        assert score == f"No priority score. It rests on {used} of 4 numbers, and a score needs at least 3."
    else:
        assert score == f"Priority score {mine['priority_score']:.3f}, the average of the ranks it has. It rests on {used} of 4 numbers."

    # the place line
    stand = ws.python_standing(reference, id)
    place = ws.text_of(read["place"])
    if stand["place"] is None:
        assert place == "It has no place, because it has no score."
    else:
        assert place == f"Place {stand['place']} of {stand['of']} industries that have a score. Equal scores share a place."

    # the note under the picker
    assert ws.text_of(read["industry-note"]) == f"About this sample: {row['case']}."

    # the four numbers
    shown = cards(read["signals"])
    assert [c[0] for c in shown] == NAMES
    for s, card in zip(ws.SIGNALS, shown):
        # which way each number ranks is part of what the page says it is
        assert ("Lower ranks higher." in card[1]) == (s == "ai_use_pct"), (id, s)
        assert ("Higher ranks higher." in card[1]) == (s != "ai_use_pct"), (id, s)
        missing = row[s] is None or s in marked
        if missing:
            assert card[2] == ("Missing, counted as 0" if fill == "zero" else "Missing"), (id, s)
        else:
            assert card[2] == expected_value(s, row[s]), (id, s)
        rank = mine["ranks"][s]
        if rank is None:
            assert card[3] == ("Not ranked: there is no number to rank." if missing else "Not ranked: no other industry has this number."), (id, s)
        else:
            others = mine["have"][s] - 1
            assert card[3] == f"Rank {rank:.3f}. Beats {round(rank * others)} of the {others} other industries that have this number.", (id, s)
        if missing and fill == "zero":
            assert "counted as 0 here" in card[4]
        elif s in marked:
            assert card[4] == "You marked this as not measured, so the sample value is ignored."
        elif s == "ai_use_pct" and row[s] is None:
            assert card[4].startswith("Suppressed in all 3 of the latest survey periods")
        elif s == "ai_use_pct" and row["ai_use_periods"] == 3:
            assert card[4] == "Average of the latest 3 survey periods."
        elif s == "ai_use_pct":
            assert card[4].startswith(f"Average of {row['ai_use_periods']} of the latest 3 survey periods")
        elif s == "small_est_share" and row[s] is None:
            assert "size class was withheld" in card[4] and "DECISIONS D4" in card[4]
        elif s == "small_est_share":
            assert card[4] == f"From {row['establishments']:,} establishments counted."
        elif row[s] is None:
            assert card[4].startswith("No workers matched")
        else:
            assert card[4] == f"From {row['sample_n']:,} sampled workers in the person file. Small samples are noisy."

    # the two ways of handling a gap, side by side
    skip = ws.python_standing(ws.python_reference(SAMPLE, withhold, "skip"), id)
    zero = ws.python_standing(ws.python_reference(SAMPLE, withhold, "zero"), id)
    compare = ws.text_of(read["compare"])
    for label, stand in (("Skipped, as the build does: ", skip), ("Counted as 0: ", zero)):
        if stand["score"] is None:
            want = f"{label}no score (it rests on {stand['used']} of 4 numbers, and a score needs at least 3)."
        else:
            want = f"{label}score {stand['score']:.3f}, place {stand['place']} of {stand['of']} (it rests on {stand['used']} of 4 numbers)."
        assert want in compare, (id, want, compare)
    gaps = ws.python_missing(SAMPLE, id, withhold)
    if gaps:
        assert f"Counting as 0 fills in {gaps} of this industry's 4 numbers" in compare
    else:
        assert "This industry has all 4 numbers, so nothing is filled in for it." in compare

    # all twelve, sorted
    headers = [ws.text_of(c) for c in ws.find_all(read["ranking"], "th") if c["attrs"].get("scope") == "col"]
    assert headers == ["Place", "Industry", "Priority score", "Numbers used", "About this sample"]
    rows = table(read["ranking"])
    order = ws.python_order(reference)
    assert [r["cells"][1] for r in rows] == [f"Sample industry {i}" for i in order]
    for r, ident in zip(rows, order):
        ref = next(x for x in reference if x["id"] == ident)
        st = ws.python_standing(reference, ident)
        assert r["cells"][0] == ("none" if st["place"] is None else str(st["place"]))
        assert r["cells"][2] == ("no score" if ref["priority_score"] is None else f"{ref['priority_score']:.3f}")
        assert r["cells"][3] == f"{ref['signals_used']} of 4"
        assert r["cells"][4] == next(x for x in SAMPLE if x["id"] == ident)["case"]
        selected = ident == id
        assert (r["cls"] == "selected") is selected
        assert (r["attrs"].get("aria-current") == "true") is selected


def test_the_page_opens_on_industry_a_handled_the_way_the_build_handles_a_gap():
    [read] = ws.run_page([{"read": READ + ["fill-skip", "fill-zero"]}])
    assert read["industry"]["value"] == "A"
    assert read["fill-skip"]["checked"] is True and read["fill-zero"]["checked"] is False
    options = ws.find_all(read["industry"], "option")
    assert [o["attrs"]["value"] for o in options] == IDS
    assert [ws.text_of(o) for o in options] == [f"Sample industry {r['id']}: {r['case']}" for r in SAMPLE]
    check_state(read, "A", "skip", {})


def test_every_industry_shows_what_python_works_out_with_a_gap_skipped_and_counted_as_zero():
    steps = []
    for fill in ("skip", "zero"):
        for id in IDS:
            steps += pick(id, fill)
            # moving back to skipping for the next industry
            steps.append({"set": [["fill-skip", "checked", True], ["fill-zero", "checked", False]], "fire": [["fill-skip", "change"]]})
    # one read per pick: the pick() steps carry the reads, the reset-to-skip steps do not
    answers = [a for a in ws.run_page(steps) if a]
    assert len(answers) == 2 * len(IDS)
    expected = [(id, fill) for fill in ("skip", "zero") for id in IDS]
    for read, (id, fill) in zip(answers, expected):
        check_state(read, id, fill, {})


@pytest.mark.parametrize("id, marks", [
    ("K", ["share_self_employed"]),
    ("A", ["ai_use_pct", "small_est_share"]),
    ("B", list(ws.SIGNALS)),
    ("F", ["ai_use_pct"]),
    ("G", ["small_est_share", "share_55_plus"]),
    ("H", ["ai_use_pct"]),
    ("L", ["share_55_plus"]),
    ("C", ["share_55_plus", "share_self_employed"]),
])
@pytest.mark.parametrize("fill", ["skip", "zero"])
def test_marking_numbers_as_not_measured_changes_what_the_page_shows_the_way_python_says(id, marks, fill):
    [read] = [a for a in ws.run_page(pick(id, fill, marks)) if a]
    check_state(read, id, fill, {id: marks})


def test_picking_another_industry_puts_the_marks_back_and_reset_puts_everything_back():
    steps = pick("K", "zero", ["share_self_employed", "ai_use_pct"])
    steps.append({"set": [["industry", "value", "B"]], "fire": [["industry", "change"]],
                  "read": ["w-ai-use", "w-small", "w-older", "w-self", "fill-zero", "fill-skip"] + READ})
    steps.append({"set": [["w-small", "checked", True]], "fire": [["w-small", "change"]]})
    steps.append({"fire": [["reset", "click"]], "read": ["w-ai-use", "w-small", "w-older", "w-self", "fill-zero", "fill-skip"] + READ})
    answers = [a for a in ws.run_page(steps) if a]
    after_pick, after_reset = answers[1], answers[2]
    # Another industry: the marks are gone, and how a gap is handled is kept, because it applies to every industry.
    assert [after_pick[b]["checked"] for b in ("w-ai-use", "w-small", "w-older", "w-self")] == [False] * 4
    assert after_pick["fill-zero"]["checked"] is True
    check_state(after_pick, "B", "zero", {})
    # Reset: skipping again, no marks, and the page shows the plain state for the industry that was picked.
    assert [after_reset[b]["checked"] for b in ("w-ai-use", "w-small", "w-older", "w-self")] == [False] * 4
    assert after_reset["fill-skip"]["checked"] is True and after_reset["fill-zero"]["checked"] is False
    check_state(after_reset, "B", "skip", {})


def test_text_from_the_sample_goes_on_the_page_as_text_never_as_markup():
    """A sample that held markup would show as plain characters, and no element would be made from it."""
    hostile = '<img src=x onerror=alert(1)> & <b>bold</b> "quoted"'
    data = ws.js_sample()
    data["industries"][0]["case"] = hostile
    sample_js = "globalThis.BackboneSample = " + json.dumps(data) + ";"
    [read] = ws.run_page([{"read": ["industry", "industry-note", "ranking"]}], sample_js=sample_js)
    assert hostile in ws.text_of(read["industry"])
    assert hostile in ws.text_of(read["industry-note"])
    assert hostile in ws.text_of(read["ranking"])
    for part in ("industry", "industry-note", "ranking"):
        assert ws.find_all(read[part], "img") == [] and ws.find_all(read[part], "b") == []
