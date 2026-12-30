"""Shared helpers for the tests of the browser page (web/, DECISIONS D11). Not a test file.

The page runs a JavaScript copy of percent_ranks() and priority() from backbone/workers.py. These helpers
run the real Python in this process, run the copy with node, and make the industries the two are compared on.
Everything that needs pandas imports it inside the function, so a test file can skip itself without it.
"""
from __future__ import annotations

import json
import math
import os
import random
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# scripts/mutate_web_copy.py points this at a copy with a deliberate edit in it.
WEB = Path(os.environ.get("BACKBONE_WEB_DIR") or ROOT / "web")
NODE = shutil.which("node")
SIGNALS = ("ai_use_pct", "small_est_share", "share_55_plus", "share_self_employed")


# ---- running the copy --------------------------------------------------------------------------------

def run_js(op: str, cases: list) -> list:
    """What the page's copy answers for each case, in one node run. See web/parity-check.js for the ops."""
    job = {"op": op, "cases": cases}
    done = subprocess.run([NODE, str(WEB / "parity-check.js")], input=json.dumps(job), capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def js_sample() -> dict:
    """The made-up industries the page ships with, read the way a browser reads sample.js."""
    code = ("const vm=require('vm');const fs=require('fs');vm.runInThisContext(fs.readFileSync(process.argv[1],'utf8'));"
            "process.stdout.write(JSON.stringify(globalThis.BackboneSample))")
    done = subprocess.run([NODE, "-e", code, str(WEB / "sample.js")], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def js_constants() -> dict:
    code = "const p=require(process.argv[1]);process.stdout.write(JSON.stringify({signals:p.SIGNALS,min:p.MIN_SIGNALS}))"
    done = subprocess.run([NODE, "-e", code, str(WEB / "priority.js")], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def run_page(steps: list, sample_js: str | None = None) -> list:
    """Run web/app.js against a stand-in for the page (tests/page_run.js) and read what it wrote.

    Each step sets some control values, fires some events, then reads some elements. The answer for a step is
    {id: dump of that element}, where a dump is a string or {"tag", "cls", "attrs", "value", "checked", "kids"}.
    """
    html = (WEB / "index.html").read_text(encoding="utf-8")
    page = Page()
    page.feed(html)
    job = {
        "ids": page.ids,
        "checked": sorted(i for i, on in page.checked.items() if on),
        "sample": sample_js,
        "steps": steps,
    }
    done = subprocess.run([NODE, str(ROOT / "tests" / "page_run.js"), str(WEB)], input=json.dumps(job), capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError("the page script stopped: " + done.stderr.strip()[:2000])
    return json.loads(done.stdout)


def text_of(dump) -> str:
    """All the text in a dump, as the browser's textContent would give it."""
    if isinstance(dump, str):
        return dump
    return "".join(text_of(kid) for kid in dump["kids"])


def find_all(dump, tag: str) -> list:
    """Every element with this tag inside a dump, in document order."""
    found = []
    if isinstance(dump, dict):
        if dump["tag"] == tag:
            found.append(dump)
        for kid in dump["kids"]:
            found += find_all(kid, tag)
    return found


# ---- the real Python ---------------------------------------------------------------------------------

def _none_if_nan(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


def python_reference(rows: list, withhold: dict | None = None, fill: str = "skip") -> list:
    """What backbone.workers works out for these industries.

    withhold maps an industry id to the numbers to treat as missing. fill "zero" replaces every missing number
    with 0 first. One dict per industry: id, signals_used, priority_score (None for no score) and ranks.
    """
    import pandas as pd

    from backbone import workers

    withhold = withhold or {}
    data = [
        {s: (math.nan if row[s] is None or s in withhold.get(row["id"], []) else float(row[s])) for s in workers.SIGNALS}
        for row in rows
    ]
    df = pd.DataFrame(data, columns=list(workers.SIGNALS), dtype="float64")
    if fill == "zero":
        df = df.fillna(0.0)
    ranks = workers.percent_ranks(df)
    scored = workers.priority(df)
    out = []
    for i, row in enumerate(rows):
        out.append({
            "id": row["id"],
            "signals_used": int(scored.iloc[i]["signals_used"]),
            "priority_score": _none_if_nan(scored.iloc[i]["priority_score"]),
            "ranks": {s: _none_if_nan(ranks.iloc[i]["r_" + s]) for s in workers.SIGNALS},
            "have": {s: int(df[s].notna().sum()) for s in workers.SIGNALS},
        })
    return out


def python_standing(reference: list, id: str) -> dict:
    """Place of one industry: 1 plus the industries with a higher score, so equal scores share a place."""
    mine = next(r for r in reference if r["id"] == id)
    scored = [r for r in reference if r["priority_score"] is not None]
    place = None
    if mine["priority_score"] is not None:
        place = 1 + sum(1 for r in scored if r["priority_score"] > mine["priority_score"])
    return {"score": mine["priority_score"], "used": mine["signals_used"], "place": place, "of": len(scored)}


def python_order(reference: list) -> list:
    """Ids, highest score first, no score last, ties in the order given."""
    keyed = sorted(range(len(reference)), key=lambda i: (reference[i]["priority_score"] is None, -(reference[i]["priority_score"] or 0.0), i))
    return [reference[i]["id"] for i in keyed]


def python_missing(rows: list, id: str, withhold: dict) -> int:
    row = next(r for r in rows if r["id"] == id)
    return sum(1 for s in SIGNALS if row[s] is None or s in withhold.get(id, []))


# ---- industries to compare on ------------------------------------------------------------------------

# Repeated values on purpose, so ties are common. 0 is a real value here: the page and the build must
# treat it as a number, and only null as missing.
POOL = [0, 1, 2, 3, 4.5, 4.5, 7, 10, 12.25, 0.5, 0.25]


def make_cases(count: int, seed: int) -> list[list[dict]]:
    """`count` sets of industries. Same seed gives the same sets. Sizes run from one industry to seventeen,
    and from every number present to every number missing."""
    rng = random.Random(seed)
    cases = []
    for _ in range(count):
        size = rng.choice([1, 2, 3, 4, 5, 8, 12, 17])
        p_missing = rng.choice([0.0, 0.0, 0.15, 0.4, 0.8, 1.0])
        distinct = rng.choice([2, 3, 5, len(POOL)])
        rows = []
        for i in range(size):
            row = {"id": f"r{i}"}
            for s in SIGNALS:
                row[s] = None if rng.random() < p_missing else rng.choice(POOL[:distinct])
            rows.append(row)
        cases.append(rows)
    return cases


def make_withhold(rows: list[dict], rng: random.Random) -> dict:
    """Mark some numbers of a few industries as not measured."""
    withhold = {}
    for row in rows:
        if rng.random() < 0.3:
            withhold[row["id"]] = [s for s in SIGNALS if rng.random() < 0.5]
    return withhold


def tie_rows(beaten: int) -> list[dict]:
    """Seventeen industries where r0 beats exactly `beaten` others on every number.

    Its four ranks are then beaten/16 each, which is exact in binary, so its score is beaten/16 to the
    last bit. For 1 that is 0.0625 and for 3 it is 0.1875: three decimals fall exactly on a half
    (62.5 and 187.5). Python rounds a half to the even neighbour (0.062 and 0.188).
    """
    k = beaten
    rows = [{"id": f"r{i}"} for i in range(17)]
    # A share: r0 is above k others, and the rest of the field is above r0.
    share_low = list(range(0, k))
    share_high = list(range(k + 1, 17))
    # AI use: r0 is below k others (lower AI use beats higher), and the rest are below it.
    ai_low = list(range(0, 16 - k))
    ai_high = list(range(17 - k, 17))
    for s in SIGNALS:
        if s == "ai_use_pct":
            others = ai_low + ai_high
            rows[0][s] = 16 - k
        else:
            others = share_low + share_high
            rows[0][s] = k
        for row, value in zip(rows[1:], others):
            row[s] = value
    return rows


# ---- the page's own html -----------------------------------------------------------------------------

class Page(HTMLParser):
    """What the tests need to know about web/index.html."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.labels_for = set()
        self.wrapped = set()
        self.controls = []
        self.scripts = []
        self.links = []
        self.anchors = []
        self.style_tags = 0
        self.inline_style = 0
        self.handlers = []
        self.checked = {}
        self.buttons = []
        self._label_depth = 0
        self._script = None
        self._button = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if "style" in a:
            self.inline_style += 1
        self.handlers += [k for k in a if k.startswith("on")]
        if tag == "style":
            self.style_tags += 1
        if tag == "script":
            self._script = {"attrs": a, "body": ""}
            self.scripts.append(self._script)
        if tag == "link":
            self.links.append(a)
        if tag == "a":
            self.anchors.append(a.get("href", ""))
        if tag == "label":
            self._label_depth += 1
            if "for" in a:
                self.labels_for.add(a["for"])
        if tag in ("input", "select", "textarea"):
            self.controls.append((tag, a))
            if self._label_depth and "id" in a:
                self.wrapped.add(a["id"])
            if tag == "input" and a.get("type") in ("checkbox", "radio") and "id" in a:
                self.checked[a["id"]] = "checked" in a
        if tag == "button":
            self._button = {"id": a.get("id"), "text": ""}
            self.buttons.append(self._button)

    def handle_endtag(self, tag):
        if tag == "script":
            self._script = None
        if tag == "label":
            self._label_depth -= 1
        if tag == "button":
            self._button = None

    def handle_data(self, data):
        if self._script is not None:
            self._script["body"] += data
        if self._button is not None:
            self._button["text"] += data
