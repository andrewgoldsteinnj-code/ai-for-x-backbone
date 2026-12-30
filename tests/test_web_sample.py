"""The made-up industries the page ships with (web/sample.js, DECISIONS D11).

The sample is there to show how a missing number is handled, so it has to contain every kind of gap, never use 0
for a missing number, and say what it is. Each industry's one-line description is checked against its numbers, so
the words cannot drift from the data.
"""
import re

import pytest

import web_support as ws

pytestmark = pytest.mark.skipif(ws.NODE is None, reason="node is not installed")

DATA = ws.js_sample() if ws.NODE else {"industries": [], "periodsInBasis": 0}
ROWS = {r["id"]: r for r in DATA["industries"]}
FIELDS = {"id", "case", "ai_use_pct", "ai_use_periods", "establishments", "small_est_share", "share_55_plus", "share_self_employed", "sample_n"}


def numbers_present(row):
    return sum(1 for s in ws.SIGNALS if row[s] is not None)


def test_twelve_industries_with_letters_for_names():
    assert [r["id"] for r in DATA["industries"]] == list("ABCDEFGHIJKL")
    assert DATA["periodsInBasis"] == 3
    cases = [r["case"] for r in DATA["industries"]]
    assert len(set(cases)) == 12 and all(c.strip() for c in cases)


def test_every_industry_has_exactly_the_documented_fields():
    for row in DATA["industries"]:
        assert set(row) == FIELDS, row["id"]


def test_values_are_in_range_and_missing_is_null_never_zero():
    for row in DATA["industries"]:
        for s in ws.SIGNALS:
            value = row[s]
            assert value is None or isinstance(value, (int, float)), (row["id"], s)
            assert value is None or value > 0, f"{row['id']} {s}: a value of 0 would read as a measurement"
        assert row["ai_use_pct"] is None or row["ai_use_pct"] < 100
        for s in ("small_est_share", "share_55_plus", "share_self_employed"):
            assert row[s] is None or row[s] < 1, (row["id"], s)
        assert 0 <= row["ai_use_periods"] <= DATA["periodsInBasis"]
        assert isinstance(row["establishments"], int) and row["establishments"] > 0
        assert row["sample_n"] is None or (isinstance(row["sample_n"], int) and row["sample_n"] > 0)


def test_the_basis_fields_agree_with_the_numbers():
    """A number and what it rests on go together: no AI use means no periods, no worker shares means no sampled workers."""
    for row in DATA["industries"]:
        assert (row["ai_use_pct"] is None) == (row["ai_use_periods"] == 0), row["id"]
        assert (row["share_55_plus"] is None) == (row["share_self_employed"] is None) == (row["sample_n"] is None), row["id"]


def test_every_kind_of_gap_is_in_the_sample():
    rows = DATA["industries"]
    assert any(r["ai_use_pct"] is None for r in rows)
    assert any(r["small_est_share"] is None for r in rows)
    assert any(r["share_55_plus"] is None for r in rows)
    assert any(0 < r["ai_use_periods"] < DATA["periodsInBasis"] for r in rows)
    assert any(numbers_present(r) == 2 for r in rows), "one industry that is just under the line for a score"
    assert any(numbers_present(r) == 1 for r in rows)
    assert any(numbers_present(r) == 3 for r in rows), "one industry that is just over the line"
    assert any(r["sample_n"] is not None and r["sample_n"] < 500 for r in rows), "a share from few sampled workers"
    ai = [r["ai_use_pct"] for r in rows if r["ai_use_pct"] is not None]
    assert len(ai) != len(set(ai)), "two industries with the same AI use, to show ties"


@pytest.mark.parametrize("keyword, test", [
    ("suppressed", lambda r: r["ai_use_pct"] is None),
    ("size class was withheld", lambda r: r["small_est_share"] is None),
    ("No workers matched", lambda r: r["sample_n"] is None),
    ("2 of 3 periods", lambda r: r["ai_use_periods"] == 2),
    ("1 of 3 periods", lambda r: r["ai_use_periods"] == 1),
    ("All four numbers present", lambda r: numbers_present(r) == 4),
    ("only two numbers", lambda r: numbers_present(r) == 2),
    ("Only one number", lambda r: numbers_present(r) == 1),
])
def test_each_description_is_true_of_its_numbers(keyword, test):
    matching = [r for r in DATA["industries"] if keyword.lower() in r["case"].lower()]
    assert matching, keyword
    for row in matching:
        assert test(row), (row["id"], row["case"])
    # and the reverse for the gaps: a gap is described wherever it happens
    if keyword == "suppressed":
        assert {r["id"] for r in DATA["industries"] if r["ai_use_pct"] is None} == {r["id"] for r in matching} | {"L"}
    if keyword == "size class was withheld":
        assert {r["id"] for r in DATA["industries"] if r["small_est_share"] is None} == {r["id"] for r in matching}


def test_the_named_examples_say_what_they_are():
    assert ROWS["I"]["ai_use_pct"] == ROWS["B"]["ai_use_pct"] and ROWS["I"]["sample_n"] == 410
    assert ROWS["K"]["sample_n"] == 95
    for s in ws.SIGNALS:
        others = [r[s] for r in DATA["industries"] if r["id"] != "K" and r[s] is not None]
        better = max(others) if s != "ai_use_pct" else min(others)
        assert (ROWS["K"][s] > better) if s != "ai_use_pct" else (ROWS["K"][s] < better), s


def test_the_file_says_it_is_made_up():
    text = (ws.WEB / "sample.js").read_text(encoding="utf-8")
    assert "Every industry and every number here is made up" in text
    assert re.search(r"A number that the source would withhold is null, never 0", text)
