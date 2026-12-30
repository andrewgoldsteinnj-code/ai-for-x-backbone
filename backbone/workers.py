"""Optional step: who works in each occupation and industry (needs pandas).

    pip install -r requirements-workers-lock.txt
    python -m backbone.fetch --workers     # about 600 MB, once
    python -m backbone.build               # the core database first
    python -m backbone.workers             # adds the tables below to backbone.sqlite

Reads the 2024 ACS 1-year person file (PUMS) straight from raw/csv_pus.zip, in chunks.
Everything is weighted by PWGTP, the person weight. Employed means ESR 1, 2, 4 or 5.
Self-employed means COW 6 or 7. The core build never imports this module, so the
repo still builds with the standard library alone. pandas is a convenience here and
can be phased out later (DECISIONS D7).

Tables added (dropped and rebuilt every run):
  occupation_workers      workers, share 55+, share self-employed, mean age, sample size, by PUMS SOC code
  occupation_industry     workers by PUMS SOC code and three-digit industry
  industry_workers        the same measures by three-digit industry
  occupation_pums_map     each O*NET occupation to the PUMS code that holds it, and how it matched
  pums_occupation_label   the Census name for each PUMS occupation code
  industry_priority       a sorting aid: equal-weight percentile ranks of four signals (DECISIONS D8)
"""
import argparse
import csv
import io
import re
import sqlite3
import sys
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
COLUMNS = ["PWGTP", "AGEP", "ESR", "SOCP", "NAICSP", "COW"]
EMPLOYED = ("1", "2", "4", "5")      # civilian or armed forces, at work or with a job
SELF_EMPLOYED = ("6", "7")           # own business, not incorporated or incorporated
CHUNK = 500_000
SIGNALS = ("ai_use_pct", "small_est_share", "share_55_plus", "share_self_employed")
MIN_SIGNALS = 3                      # an industry needs this many signals to get a score


def naics3(code):
    """PUMS industry code -> three-digit NAICS, or None.

    PUMS codes mix digits with placeholders (113M, 22S, 3MS) and construction is the single
    two-digit code 23. Only a code whose first three characters are digits gets a three-digit
    industry; the rest stay out of industry_workers and are counted as uncovered.
    """
    return code[:3] if isinstance(code, str) and re.fullmatch(r"\d{3}.*", code) else None


def read_person_file(zip_path, names=("psam_pusa.csv", "psam_pusb.csv")):
    """Yield one filtered chunk at a time: employed people with an occupation code."""
    with zipfile.ZipFile(zip_path) as z:
        for name in names:
            with z.open(name) as f:
                for ch in pd.read_csv(f, usecols=COLUMNS, dtype=str, chunksize=CHUNK):
                    ch = ch[ch["ESR"].isin(EMPLOYED) & ch["SOCP"].notna() & ch["PWGTP"].notna()
                            & ch["AGEP"].notna()]
                    yield ch


def prepare(ch):
    out = pd.DataFrame({
        "socp": ch["SOCP"].str.strip(),
        "naics_raw": ch["NAICSP"],
        "naics3": ch["NAICSP"].map(naics3),
        "w": ch["PWGTP"].astype("int64"),
        "age": ch["AGEP"].astype("int64"),
        "self_emp": ch["COW"].isin(SELF_EMPLOYED),
    })
    out["w55"] = out["w"] * (out["age"] >= 55)
    out["wself"] = out["w"] * out["self_emp"]
    out["wage"] = out["w"] * out["age"]
    return out


def summarize(chunks):
    """Add up the weighted pieces chunk by chunk, so the full file never sits in memory."""
    occ, occ_ind, ind, uncovered = [], [], [], [0, 0]
    for ch in chunks:
        p = prepare(ch)
        occ.append(p.groupby("socp").agg(workers=("w", "sum"), w55=("w55", "sum"), wself=("wself", "sum"),
                                         wage=("wage", "sum"), sample_n=("w", "size")))
        has = p[p["naics3"].notna()]
        uncovered[0] += int(p["w"].sum())
        uncovered[1] += int(has["w"].sum())
        occ_ind.append(has.groupby(["socp", "naics3"]).agg(workers=("w", "sum")))
        ind.append(has.groupby("naics3").agg(workers=("w", "sum"), w55=("w55", "sum"), wself=("wself", "sum"),
                                             sample_n=("w", "size")))
    add = lambda parts: pd.concat(parts).groupby(level=list(range(parts[0].index.nlevels))).sum()  # noqa: E731
    occ, occ_ind, ind = add(occ), add(occ_ind), add(ind)
    occ["share_55_plus"] = (occ.w55 / occ.workers).round(3)
    occ["share_self_employed"] = (occ.wself / occ.workers).round(3)
    occ["mean_age"] = (occ.wage / occ.workers).round(1)
    occ = occ.reset_index().rename(columns={"socp": "pums_socp"})[
        ["pums_socp", "workers", "share_55_plus", "share_self_employed", "mean_age", "sample_n"]]
    occ_ind = occ_ind.reset_index().rename(columns={"socp": "pums_socp", "naics3": "naics3"})
    occ_ind["share_of_occupation"] = (occ_ind.workers / occ_ind.groupby("pums_socp").workers.transform("sum")).round(3)
    ind["share_55_plus"] = (ind.w55 / ind.workers).round(3)
    ind["share_self_employed"] = (ind.wself / ind.workers).round(3)
    ind = ind.reset_index()[["naics3", "workers", "share_55_plus", "share_self_employed", "sample_n"]]
    total, with_industry = uncovered
    return occ, occ_ind, ind, (with_industry / total if total else None)


def to_pums(soc6, codes):
    """Map a 6-digit SOC code to the PUMS occupation code that holds it.

    PUMS groups some occupations (1110XX, 1191XX) or ends them in 0 (112030). Returns
    (code, how) with how in exact, grouped or none.
    """
    if soc6 in codes:
        return soc6, "exact"
    for cand in (soc6[:5] + "0", soc6[:4] + "00"):
        if cand in codes:
            return cand, "grouped"
    for k in (5, 4, 3, 2):
        cand = soc6[:k] + "X" * (6 - k)
        if cand in codes:
            return cand, "grouped"
    return None, "none"


def pums_labels(dictionary_path):
    """{PUMS occupation code: Census title} from the data dictionary."""
    out = {}
    with open(dictionary_path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) >= 7 and row[0] == "VAL" and row[1] == "SOCP" and row[4].strip('"'):
                out[row[4]] = row[6]
    return out


def percent_ranks(industries):
    """Each signal as a percent rank, 0 to 1, among the industries that have it.

    Lower AI use ranks high, and so do smaller establishments, an older workforce and more
    self-employment. Ties share the lowest rank. A missing value stays missing, and a signal
    that only one industry has gets no ranks at all, because one value has nothing to be ranked against.
    """
    ranks = pd.DataFrame(index=industries.index)
    for s in SIGNALS:
        x = industries[s]
        # percent rank among the rows that have the signal: (rank - 1) / (n - 1); ties share the lowest rank
        r = x.rank(method="min", ascending=(s != "ai_use_pct"))
        n = x.notna().sum()
        ranks["r_" + s] = (r - 1) / (n - 1) if n > 1 else float("nan")
    return ranks


def priority(industries):
    """Equal-weight percentile ranks, 0 to 1, on up to four signals, then their mean.

    Lower AI use ranks high, and so do smaller establishments, an older workforce and more
    self-employment. A signal that is missing is skipped, not zero, and `signals_used`
    says how many the score rests on. Industries with fewer than MIN_SIGNALS get no score.
    This is a sorting aid, not a measurement (DECISIONS D8).
    """
    df = industries.copy()
    ranks = percent_ranks(df)
    df["signals_used"] = ranks.notna().sum(axis=1)
    df["priority_score"] = ranks.mean(axis=1).round(3)
    df.loc[df["signals_used"] < MIN_SIGNALS, "priority_score"] = float("nan")
    return df


def build(db_path, zip_path, dictionary_path):
    db = sqlite3.connect(db_path)
    try:
        if not db.execute("SELECT name FROM sqlite_master WHERE name='industries'").fetchone():
            raise SystemExit("run `python -m backbone.build` first")
        occ, occ_ind, ind, coverage = summarize(read_person_file(zip_path))
        labels = pums_labels(dictionary_path)
        codes = set(occ["pums_socp"])
        onet = pd.read_sql("SELECT onet_code FROM occupations", db)
        onet["soc_code"] = onet["onet_code"].str.split(".").str[0].str.replace("-", "", regex=False)
        mapped = onet["soc_code"].map(lambda s: to_pums(s, codes))
        onet["pums_socp"] = mapped.map(lambda t: t[0])
        onet["pums_match"] = mapped.map(lambda t: t[1])

        for t in ("occupation_workers", "occupation_industry", "industry_workers", "occupation_pums_map",
                  "pums_occupation_label", "industry_priority"):
            db.execute(f"DROP TABLE IF EXISTS {t}")
        occ.to_sql("occupation_workers", db, index=False)
        occ_ind.to_sql("occupation_industry", db, index=False)
        ind.to_sql("industry_workers", db, index=False)
        onet.to_sql("occupation_pums_map", db, index=False)
        pd.DataFrame({"pums_socp": list(labels), "census_title": list(labels.values())}
                     ).to_sql("pums_occupation_label", db, index=False)

        base = pd.read_sql("SELECT naics3, title, ai_use_pct, ai_use_periods, small_est_share, "
                           "establishments FROM industries", db)
        base = base.merge(ind[["naics3", "share_55_plus", "share_self_employed", "sample_n"]], on="naics3", how="left")
        priority(base).sort_values("priority_score", ascending=False).to_sql("industry_priority", db, index=False)

        db.execute("INSERT OR REPLACE INTO build_info VALUES ('acs_share_of_workers_with_3digit_industry', ?)",
                   (None if coverage is None else f"{coverage:.3f}",))
        manifest = ROOT / "raw" / "SOURCES.json"
        if manifest.exists():
            import json
            for s in json.loads(manifest.read_text()).values():
                db.execute("INSERT OR REPLACE INTO sources VALUES (?,?,?,?,?,?,?,?)",
                           (s["name"], s["file"], s["url"], s["version"], s["license"],
                            s["retrieved"], s["sha256"], s["bytes"]))
        db.commit()
        return {"occupations": len(occ), "occupation_industry": len(occ_ind), "industries": len(ind),
                "onet_matched": int((onet.pums_match != "none").sum()), "onet_total": len(onet),
                "industry_coverage": coverage}
    finally:
        db.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "backbone.sqlite"))
    args = ap.parse_args()
    zip_path, dictionary = RAW / "csv_pus.zip", RAW / "PUMS_Data_Dictionary_2024.csv"
    if not zip_path.exists() or not dictionary.exists():
        print("run `python -m backbone.fetch --workers` first", file=sys.stderr)
        return 1
    print(build(args.db, zip_path, dictionary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
