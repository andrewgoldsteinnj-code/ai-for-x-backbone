"""Parsers and the full build, on tiny made-up inputs. No network and no raw/ folder needed."""
import io
import json
import sqlite3
import zipfile
from xml.sax.saxutils import escape

import pytest

from backbone import build, xlsx


def make_xlsx(path, sheets):
    """Write a minimal .xlsx: sheets = {name: [[cell, ...], ...]}, cells as inline strings."""
    names = list(sheets)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml",
                   '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{n}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, n in enumerate(names))
                   + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i + 1}" Target="worksheets/sheet{i + 1}.xml"/>'
                             for i in range(len(names))) + "</Relationships>")
        for i, n in enumerate(names):
            body = ""
            for r, row in enumerate(sheets[n], 1):
                cells = "".join(
                    f'<c r="{chr(65 + c)}{r}" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>'
                    for c, v in enumerate(row) if v is not None)
                body += f'<row r="{r}">{cells}</row>'
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml",
                       '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                       f"<sheetData>{body}</sheetData></worksheet>")


def test_pct_reads_numbers_and_treats_census_markers_as_missing():
    assert build.pct("12.5%") == 12.5
    assert build.pct("S") is None and build.pct(".") is None and build.pct(None) is None


BTOS = [
    ["Subsector", "Question ID", "Question", "Answer ID", "Answer", "202624", "202623", "202622", "202621"],
    ["484", "7", "q", "1", "Yes", "8.0%", "S", "10.0%", "99.0%"],
    ["484", "7", "q", "2", "No", "70.0%", "70.0%", "70.0%", "70.0%"],
    ["484", "8", "q", "1", "Yes", "50.0%", "50.0%", "50.0%", "50.0%"],
    ["722", "7", "q", "1", "Yes", "S", "S", "S", "20.0%"],
]


def test_btos_averages_only_the_latest_three_periods_and_counts_what_it_used():
    out, periods = build.btos_ai_use(BTOS)
    assert periods == ["202624", "202623", "202622"]
    assert out["484"] == (9.0, 2)          # 202621 is outside the window, 'S' is skipped
    assert out["722"] == (None, 0)         # nothing usable: unknown, not zero


def test_naics_three_digit_keeps_only_three_digit_codes():
    rows = [["Seq", "code", "title"], [None, None, None], ["1", "11", "Ag"], ["2", "111", "Crop"],
            ["3", "1111", "Oilseed"], ["4", "31-33", "Manufacturing"]]
    assert build.naics_three_digit(rows) == {"111": "Crop"}


def cbp_text(rows):
    cols = ["uscode", "naics", "lfo", "est"] + list(build.SIZE_CLASSES)
    lines = [",".join(f'"{c}"' for c in cols)]
    for naics, lfo, est, sizes in rows:
        lines.append(",".join([f'"98"', f'"{naics}"', f'"{lfo}"', str(est)] + [str(s) for s in sizes]))
    return "\n".join(lines)


def test_cbp_uses_only_the_total_rows_and_a_withheld_size_makes_the_share_unknown():
    text = cbp_text([
        ("484110", "-", 10, [4, 2, 1, 1, 1, 1, 0, 0, 0]),
        ("484110", "C", 99, [9, 9, 9, 9, 9, 9, 9, 9, 9]),     # legal-form row: must not be counted
        ("484121", "-", 5, ["N", 1, 1, 1, 1, 1, 0, 0, 0]),   # a size class withheld
    ])
    out = build.cbp_six_digit(text)
    assert out["484110"] == (10, 7, 10)
    assert out["484121"] == (5, 0, 0)


def test_cbp_rolls_up_through_the_concordance_and_reports_split_codes_as_unallocated():
    cbp6 = {"447110": (100, 60, 100),   # 2017 code that became 457110 in 2022
            "333997": (30, 10, 30)}     # 2017 code that splits into 333998 and 333999
    conc = {"447110": ["457110"], "333997": ["333998", "333999"]}
    out = build.cbp_by_2022_industry(cbp6, conc)
    assert out["457"] == {"est": 100, "small": 60, "known": 100, "unallocated": 0}
    assert out["333"]["est"] == 0 and out["333"]["unallocated"] == 30


def test_concordance_maps_2017_codes_to_2022_codes():
    rows = [["h", "h", "h", "h"], ["333998", "x", "333997", "y"], ["333998", "x", "333999", "y"],
            ["457110", "x", "447110", "y"]]
    assert build.concordance(rows) == {"333997": ["333998"], "333999": ["333998"], "447110": ["457110"]}


def ec_text(rows):
    head = "#GEOTYPE|INDLEVEL|NAICS2022|TYPOP|SUMUFI|CONCENFI|FIRM|FIRM_F|VAL_PCT|VAL_PCT_F"
    return head + "\n" + "\n".join("|".join(r) for r in rows)


def test_economic_census_single_unit_share_and_withheld_counts():
    text = ec_text([
        ["01", "3", "484", "00", "001", "", "100", "", "", ""],
        ["01", "3", "484", "00", "200", "", "98", "", "", ""],
        ["01", "3", "485", "00", "001", "", "50", "", "", ""],
        ["01", "3", "485", "00", "200", "", "0", "D", "", ""],     # withheld: unknown, not zero
        ["01", "4", "4841", "00", "001", "", "7", "", "", ""],     # not a 3-digit row
    ])
    out = build.ec_single_unit_share(text)
    assert out["484"] == (100, 0.98)
    assert out["485"] == (50, None)
    assert "4841" not in out


def test_economic_census_top4_revenue_share():
    text = ec_text([["01", "3", "484", "00", "", "604", "4", "", "8.3", ""],
                    ["01", "3", "484", "00", "", "608", "8", "", "13.0", ""],
                    ["01", "3", "485", "00", "", "604", "4", "D", "0", "D"]])
    assert build.ec_top4_revenue_share(text) == {"484": 8.3, "485": None}


def test_xlsx_reader_reads_sheets_by_name(tmp_path):
    p = tmp_path / "t.xlsx"
    make_xlsx(p, {"A": [["x", "y"]], "B": [["only", None, "third"]]})
    assert list(xlsx.rows(p, "A")) == [["x", "y"]]
    assert list(xlsx.rows(p, "B")) == [["only", None, "third"]]


def test_full_build_from_tiny_inputs(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    make_xlsx(raw / "Subsector.xlsx", {"Response Estimates": BTOS})
    make_xlsx(raw / "2-6 digit_2022_Codes.xlsx",
              {"s": [["Seq", "code", "title"], [None, None, None], ["1", "484", "Truck Transportation"]]})
    make_xlsx(raw / "2022_to_2017_NAICS.xlsx",
              {"s": [["t"], ["n"], ["h", "h", "h", "h"], ["484110", "x", "484110", "y"]]})
    with zipfile.ZipFile(raw / "cbp23us.zip", "w") as z:
        z.writestr("cbp23us.txt", cbp_text([("484110", "-", 10, [4, 2, 1, 1, 1, 1, 0, 0, 0])]))
    with zipfile.ZipFile(raw / "EC2200SIZESUMU.zip", "w") as z:
        z.writestr("EC2200SIZESUMU.dat", ec_text([["01", "3", "484", "00", "001", "", "100", "", "", ""],
                                                  ["01", "3", "484", "00", "200", "", "98", "", "", ""]]))
    with zipfile.ZipFile(raw / "EC2200SIZECONCEN.zip", "w") as z:
        z.writestr("EC2200SIZECONCEN.dat", ec_text([["01", "3", "484", "00", "", "604", "4", "", "8.3", ""]]))
    with zipfile.ZipFile(raw / "db_31_0_text.zip", "w") as z:
        z.writestr("db_31_0_text/Occupation Data.txt", "code\ttitle\tdesc\n53-3032.00\tTruck Drivers\td\n")
        z.writestr("db_31_0_text/Software Skills.txt",
                   "code\tex\tid\tel\thot\tdem\n53-3032.00\tFleet app\t2.E\tRouting\tY\tN\n")
        z.writestr("db_31_0_text/Sample of Reported Titles.txt", "code\ttitle\tshown\n53-3032.00\tTrucker\tY\n")
    (raw / "SOURCES.json").write_text(json.dumps({"x": {
        "name": "x", "file": "f", "url": "u", "version": "v", "license": "l",
        "retrieved": "2026-12-06", "sha256": "0" * 64, "bytes": 1}}))
    tracking = tmp_path / "tracking"
    tracking.mkdir()
    (tracking / "review_status.csv").write_text("item,status,note\n484,researched,a note\n")
    monkeypatch.setattr(build, "TRACKING", tracking)

    tracked_before = (tracking / "review_status.csv").read_bytes()
    out = tmp_path / "b.sqlite"
    counts = build.build(out, raw)
    assert (tracking / "review_status.csv").read_bytes() == tracked_before   # tracking is read, never written
    assert counts == {"industries": 1, "occupations": 1, "occupation_software": 1, "occupation_titles": 1}
    db = sqlite3.connect(out)
    row = db.execute("SELECT naics3, ai_use_pct, ai_use_periods, establishments, small_est_share, "
                     "single_unit_share, top4_revenue_pct FROM industries").fetchone()
    assert row == ("484", 9.0, 2, 10, 0.7, 0.98, 8.3)
    assert db.execute("SELECT * FROM review_status").fetchall() == [("484", "researched", "a note")]
    assert db.execute("SELECT software_examples, hot_technology_examples FROM occupation_software_count"
                      ).fetchone() == (1, 1)
    assert db.execute("SELECT naics3 FROM industry_low_ai_use").fetchall() == [("484",)]
    # A rebuild starts from nothing: the file is replaced, not appended to.
    assert build.build(out, raw) == counts
