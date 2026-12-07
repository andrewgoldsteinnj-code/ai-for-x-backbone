"""The optional pandas step, on a tiny made-up person file. Skipped if pandas isn't installed."""
import io
import sqlite3
import zipfile

import pytest

pd = pytest.importorskip("pandas")

from backbone import workers  # noqa: E402

HEADER = "RT,PWGTP,AGEP,COW,ESR,NAICSP,SOCP"


def person_zip(path, rows):
    a, b = rows[: len(rows) // 2], rows[len(rows) // 2:]
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("psam_pusa.csv", "\n".join([HEADER] + [",".join(r) for r in a]) + "\n")
        z.writestr("psam_pusb.csv", "\n".join([HEADER] + [",".join(r) for r in b]) + "\n")


# RT, PWGTP, AGEP, COW, ESR, NAICSP, SOCP
ROWS = [
    ["P", "10", "60", "1", "1", "4841", "533032"],   # truck driver, 55+, employee, industry 484
    ["P", "30", "30", "6", "1", "4841", "533032"],   # younger, self-employed
    ["P", "20", "40", "1", "1", "22S", "533032"],    # industry code with a placeholder: no 3-digit industry
    ["P", "99", "70", "1", "6", "4841", "533032"],   # not in the labor force: left out
    ["P", "50", "50", "1", "1", "4841", "1110XX"],   # a grouped PUMS occupation
    ["P", "40", "45", "1", "1", "4841", ""],         # no occupation code: left out
]


def test_naics3_keeps_only_codes_that_start_with_three_digits():
    assert workers.naics3("4841") == "484"
    assert workers.naics3("2211P") == "221"
    assert workers.naics3("22S") is None and workers.naics3("23") is None and workers.naics3(None) is None


def test_summarize_weights_everything_and_leaves_out_people_who_are_not_employed(tmp_path):
    zp = tmp_path / "p.zip"
    person_zip(zp, ROWS)
    occ, occ_ind, ind, coverage = workers.summarize(workers.read_person_file(zp))
    t = occ.set_index("pums_socp").loc["533032"]
    assert t.workers == 60 and t.sample_n == 3                 # 10 + 30 + 20; the weight-99 non-worker is out
    assert t.share_55_plus == round(10 / 60, 3)
    assert t.share_self_employed == round(30 / 60, 3)
    assert t.mean_age == round((10 * 60 + 30 * 30 + 20 * 40) / 60, 1)
    assert set(occ["pums_socp"]) == {"533032", "1110XX"}
    i = ind.set_index("naics3").loc["484"]
    assert i.workers == 90 and i.share_self_employed == round(30 / 90, 3)
    assert coverage == pytest.approx(90 / 110)                 # the weight-20 worker had no 3-digit industry
    share = occ_ind.set_index(["pums_socp", "naics3"]).loc[("533032", "484")].share_of_occupation
    assert share == round(40 / 40, 3)


def test_to_pums_matches_exact_grouped_and_none():
    codes = {"533032", "1110XX", "112030", "1191XX"}
    assert workers.to_pums("533032", codes) == ("533032", "exact")
    assert workers.to_pums("111021", codes) == ("1110XX", "grouped")
    assert workers.to_pums("112031", codes) == ("112030", "grouped")
    assert workers.to_pums("119199", codes) == ("1191XX", "grouped")
    assert workers.to_pums("999999", codes) == (None, "none")


def test_priority_ranks_only_known_signals_and_scores_nothing_on_too_few():
    df = pd.DataFrame({
        "naics3": ["a", "b", "c", "d"],
        "ai_use_pct": [5.0, 20.0, 40.0, None],
        "small_est_share": [0.9, 0.5, 0.1, 0.5],
        "share_55_plus": [0.4, 0.3, 0.2, 0.3],
        "share_self_employed": [0.3, 0.2, 0.1, None],
    })
    out = workers.priority(df).set_index("naics3")
    assert out.loc["a", "priority_score"] == 1.0               # top rank on every signal
    assert out.loc["c", "priority_score"] == 0.0
    assert out.loc["d", "signals_used"] == 2 and pd.isna(out.loc["d", "priority_score"])
    assert out.loc["a", "signals_used"] == 4


def test_full_step_adds_tables_to_a_core_database(tmp_path):
    db = tmp_path / "b.sqlite"
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE industries(naics3 TEXT, title TEXT, ai_use_pct REAL, ai_use_periods INTEGER,
                                establishments INTEGER, small_est_share REAL);
        INSERT INTO industries VALUES ('484','Truck Transportation',8.0,3,100,0.9);
        CREATE TABLE occupations(onet_code TEXT, title TEXT);
        INSERT INTO occupations VALUES ('53-3032.00','Heavy Truck Drivers'),('11-1011.00','Chief Executives'),
                                       ('99-9999.00','Nothing');
        CREATE TABLE build_info(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE sources(name TEXT PRIMARY KEY, file TEXT, url TEXT, version TEXT, license TEXT,
                             retrieved TEXT, sha256 TEXT, bytes INTEGER);""")
    con.commit()
    con.close()
    zp = tmp_path / "p.zip"
    person_zip(zp, ROWS)
    d = tmp_path / "dict.csv"
    d.write_text('VAL,SOCP,C,6,"533032","533032","TRN-Truck Drivers"\n'
                 'VAL,SOCP,C,6,"1110XX","1110XX","MGR-Chief Executives"\n')
    summary = workers.build(db, zp, d)
    assert summary["onet_matched"] == 2 and summary["onet_total"] == 3
    con = sqlite3.connect(db)
    assert con.execute("SELECT pums_match FROM occupation_pums_map ORDER BY onet_code").fetchall() == [
        ("grouped",), ("exact",), ("none",)]
    assert con.execute("SELECT census_title FROM pums_occupation_label WHERE pums_socp='533032'").fetchone() == (
        "TRN-Truck Drivers",)
    assert con.execute("SELECT workers FROM industry_workers WHERE naics3='484'").fetchone() == (90,)
    assert con.execute("SELECT value FROM build_info WHERE key='acs_share_of_workers_with_3digit_industry'"
                       ).fetchone() == ("0.818",)
    # One industry can't be ranked against others, so it gets no signals and no score.
    assert con.execute("SELECT signals_used, priority_score FROM industry_priority").fetchone() == (0, None)
    con.close()
    assert workers.build(db, zp, d) == summary                  # a second run replaces, not appends


def test_workers_refuses_to_run_before_the_core_build(tmp_path):
    db = tmp_path / "empty.sqlite"
    sqlite3.connect(db).close()
    with pytest.raises(SystemExit):
        workers.build(db, tmp_path / "x.zip", tmp_path / "y.csv")
