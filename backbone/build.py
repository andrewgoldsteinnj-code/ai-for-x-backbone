"""Rebuild backbone.sqlite from raw/ (run `python -m backbone.fetch` first).

    python -m backbone.build [--out backbone.sqlite]

Rebuilt from scratch every time, from the raw files only. Standard library only.
Human notes live in tracking/*.csv, which this reads and never writes.
"""
import argparse
import csv
import io
import json
import re
import sqlite3
import sys
import zipfile
from pathlib import Path

from backbone import xlsx

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
TRACKING = ROOT / "tracking"
AI_QUESTION = "7"      # "did this business use AI in any of its business functions?"
AI_YES = "1"
N_PERIODS = 3          # the latest BTOS collection periods averaged
SIZE_CLASSES = ("n<5", "n5_9", "n10_19", "n20_49", "n50_99", "n100_249", "n250_499", "n500_999", "n1000")
SMALL_CLASSES = SIZE_CLASSES[:3]   # CBP establishments under 20 employees


def pct(text):
    """'12.5%' -> 12.5. The Census suppresses ('S') or lacks ('.', blank) many cells: None."""
    if text is None:
        return None
    m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*%\s*", str(text))
    return float(m.group(1)) if m else None


def btos_ai_use(rows):
    """{industry code: (mean % of businesses using AI, number of periods averaged)}.

    Uses the N_PERIODS most recent period columns. Periods the Census suppressed
    or left blank are skipped, so the count says how much the mean rests on.
    """
    rows = iter(rows)
    header = next(rows)
    periods = [(i, h) for i, h in enumerate(header) if h and re.fullmatch(r"\d{6}", str(h))]
    latest = sorted(periods, key=lambda p: p[1], reverse=True)[:N_PERIODS]
    out = {}
    for r in rows:
        if len(r) < 5 or r[1] != AI_QUESTION or r[3] != AI_YES:
            continue
        vals = [pct(r[i]) for i, _ in latest if i < len(r)]
        vals = [v for v in vals if v is not None]
        out[r[0]] = (sum(vals) / len(vals) if vals else None, len(vals))
    return out, [h for _, h in latest]


def naics_three_digit(rows):
    out = {}
    for r in rows:
        code = (r[1] if len(r) > 1 else None) or ""
        if re.fullmatch(r"\d{3}", code.strip()):
            out[code.strip()] = (r[2] or "").strip()
    return out


def _int(text):
    return int(text) if re.fullmatch(r"\d+", str(text).strip()) else None


def cbp_six_digit(text):
    """{2017 NAICS code: (establishments, establishments with a known size class under 20, with known sizes)}.

    County Business Patterns 2023 still uses NAICS 2017 (it lists 447110, which 2022 NAICS dropped).
    Only the all-types-of-operation rows (lfo "-") are used; the other lfo rows split the same
    establishments by legal form and would double count.
    """
    out = {}
    for row in csv.DictReader(io.StringIO(text)):
        if row["lfo"] != "-" or not re.fullmatch(r"\d{6}", row["naics"]):
            continue
        est = _int(row["est"])
        sizes = [_int(row[c]) for c in SIZE_CLASSES]
        small = [_int(row[c]) for c in SMALL_CLASSES]
        known = est if est is not None and all(v is not None for v in sizes) else 0
        small_n = sum(small) if known else 0
        out[row["naics"]] = (est or 0, small_n, known)
    return out


def concordance(rows):
    """{2017 code: [2022 codes]} from the Census 2022-to-2017 concordance."""
    out = {}
    for r in rows:
        if len(r) > 2 and re.fullmatch(r"\d{6}", r[0] or "") and re.fullmatch(r"\d{6}", r[2] or ""):
            out.setdefault(r[2], []).append(r[0])
    return out


def cbp_by_2022_industry(cbp6, conc):
    """Roll 2017-coded CBP counts up to 2022 three-digit industries.

    A 2017 code that maps to exactly one 2022 code moves over whole. A 2017 code that
    splits across several 2022 codes can't be divided from this data, so its establishments
    are not assigned; they are counted in `unallocated` on every 2022 industry it touches,
    so a reader can see how much is missing.
    Returns {naics3: {"est", "small", "known", "unallocated"}}.
    """
    out = {}

    def slot(code):
        return out.setdefault(code[:3], {"est": 0, "small": 0, "known": 0, "unallocated": 0})

    for code17, (est, small, known) in cbp6.items():
        targets = conc.get(code17, [])
        if len(targets) == 1:
            d = slot(targets[0])
            d["est"] += est
            d["small"] += small
            d["known"] += known
        else:
            for prefix in {t[:3] for t in targets}:
                slot(prefix + "000")["unallocated"] += est
    return out


def _ec_rows(text):
    lines = text.splitlines()
    lines[0] = lines[0].lstrip("#")
    return csv.DictReader(lines, delimiter="|")


def ec_single_unit_share(text):
    """{code: (firms, share of firms that are single-unit)} from the 2022 Economic Census.

    Employer firms only. None where the Census withheld either count.
    """
    firms = {}
    for r in _ec_rows(text):
        if r["INDLEVEL"] != "3" or r["TYPOP"] != "00" or r["SUMUFI"] not in ("001", "200"):
            continue
        ok = r["FIRM_F"] == ""
        firms.setdefault(r["NAICS2022"], {})[r["SUMUFI"]] = int(r["FIRM"]) if ok and r["FIRM"] else None
    out = {}
    for code, d in firms.items():
        total, single = d.get("001"), d.get("200")
        out[code] = (total, single / total if total and single is not None else None)
    return out


def ec_top4_revenue_share(text):
    """{code: % of revenue taken by the 4 largest firms} (CONCENFI 604)."""
    out = {}
    for r in _ec_rows(text):
        if r["INDLEVEL"] == "3" and r["TYPOP"] == "00" and r["CONCENFI"] == "604":
            out[r["NAICS2022"]] = float(r["VAL_PCT"]) if r["VAL_PCT_F"] == "" and r["VAL_PCT"] else None
    return out


def onet_tables(z):
    def lines(name):
        text = z.read(f"db_31_0_text/{name}.txt").decode("utf-8")
        return list(csv.reader(io.StringIO(text), delimiter="\t"))[1:]
    occ = [(r[0], r[1]) for r in lines("Occupation Data")]
    software = [(r[0], r[1], r[2], r[3], r[4], r[5]) for r in lines("Software Skills")]
    titles = [(r[0], r[1]) for r in lines("Sample of Reported Titles")]
    return occ, software, titles


SCHEMA = """
CREATE TABLE sources(name TEXT PRIMARY KEY, file TEXT, url TEXT, version TEXT, license TEXT,
                     retrieved TEXT, sha256 TEXT, bytes INTEGER);
CREATE TABLE industries(naics3 TEXT PRIMARY KEY, title TEXT,
    ai_use_pct REAL, ai_use_periods INTEGER,          -- BTOS, mean of latest periods
    establishments INTEGER, small_est_share REAL,     -- CBP 2023 (NAICS 2017 mapped to 2022), under 20 employees
    est_unallocated INTEGER,                          -- CBP establishments in split 2017 codes, not assigned here
    firms INTEGER, single_unit_share REAL,            -- 2022 Economic Census, employer firms
    top4_revenue_pct REAL);                           -- 2022 Economic Census
CREATE TABLE occupations(onet_code TEXT PRIMARY KEY, title TEXT);
CREATE TABLE occupation_software(onet_code TEXT, example TEXT, element_id TEXT,
                                 element TEXT, hot_technology TEXT, in_demand TEXT);
CREATE TABLE occupation_titles(onet_code TEXT, reported_title TEXT);
CREATE TABLE review_status(item TEXT PRIMARY KEY, status TEXT, note TEXT);
CREATE TABLE build_info(key TEXT PRIMARY KEY, value TEXT);

-- Lowest recent AI use first. A rank is only shown where the BTOS mean rests on 2 or 3 periods.
CREATE VIEW industry_low_ai_use AS
SELECT naics3, title, ai_use_pct, ai_use_periods, establishments, small_est_share, est_unallocated,
       single_unit_share, top4_revenue_pct
FROM industries WHERE ai_use_pct IS NOT NULL AND ai_use_periods >= 2
ORDER BY ai_use_pct ASC;

CREATE VIEW occupation_software_count AS
SELECT o.onet_code, o.title, COUNT(DISTINCT s.example) AS software_examples,
       COUNT(DISTINCT CASE WHEN s.hot_technology = 'Y' THEN s.example END) AS hot_technology_examples
FROM occupations o LEFT JOIN occupation_software s USING (onet_code) GROUP BY o.onet_code;
"""


def read_tracking():
    path = TRACKING / "review_status.csv"
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return [(r["item"], r["status"], r.get("note", "")) for r in csv.DictReader(f)]


def build(out_path: Path, raw: Path = RAW) -> dict:
    manifest = json.loads((raw / "SOURCES.json").read_text())
    if out_path.exists():
        out_path.unlink()
    db = sqlite3.connect(out_path)
    db.executescript(SCHEMA)
    for s in manifest.values():
        db.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?)",
                   (s["name"], s["file"], s["url"], s["version"], s["license"],
                    s["retrieved"], s["sha256"], s["bytes"]))

    naics = naics_three_digit(xlsx.rows(raw / "2-6 digit_2022_Codes.xlsx"))
    ai, periods = btos_ai_use(xlsx.rows(raw / "Subsector.xlsx", "Response Estimates"))
    with zipfile.ZipFile(raw / "cbp23us.zip") as z:
        cbp6 = cbp_six_digit(z.read("cbp23us.txt").decode("latin-1"))
    cbp = cbp_by_2022_industry(cbp6, concordance(xlsx.rows(raw / "2022_to_2017_NAICS.xlsx")))
    with zipfile.ZipFile(raw / "EC2200SIZESUMU.zip") as z:
        sumu = ec_single_unit_share(z.read("EC2200SIZESUMU.dat").decode("utf-8"))
    with zipfile.ZipFile(raw / "EC2200SIZECONCEN.zip") as z:
        concen = ec_top4_revenue_share(z.read("EC2200SIZECONCEN.dat").decode("utf-8"))

    for code, title in sorted(naics.items()):
        a = ai.get(code, (None, 0))
        e = cbp.get(code)
        est, share, unalloc = ((e["est"], e["small"] / e["known"] if e["known"] else None, e["unallocated"])
                               if e else (None, None, None))
        s = sumu.get(code, (None, None))
        db.execute("INSERT INTO industries VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (code, title, a[0], a[1], est, share, unalloc, s[0], s[1], concen.get(code)))

    with zipfile.ZipFile(raw / "db_31_0_text.zip") as z:
        occ, software, titles = onet_tables(z)
    db.executemany("INSERT INTO occupations VALUES (?,?)", occ)
    db.executemany("INSERT INTO occupation_software VALUES (?,?,?,?,?,?)", software)
    db.executemany("INSERT INTO occupation_titles VALUES (?,?)", titles)
    db.executemany("INSERT OR REPLACE INTO review_status VALUES (?,?,?)", read_tracking())
    db.execute("INSERT INTO build_info VALUES ('btos_periods_averaged', ?)", (",".join(periods),))
    db.commit()
    counts = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("industries", "occupations", "occupation_software", "occupation_titles")}
    db.close()
    return counts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "backbone.sqlite"))
    args = ap.parse_args()
    if not (RAW / "SOURCES.json").exists():
        print("raw/ is empty: run `python -m backbone.fetch` first", file=sys.stderr)
        return 1
    print(build(Path(args.out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
