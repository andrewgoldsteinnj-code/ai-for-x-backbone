"""Tests for the browser page itself (web/, DECISIONS D11): what it may load, what it may call, and what it says.

The page must run only in the browser. Its content security policy forbids every request, and these tests check
that the page's own files stay inside that: no inline script or style, no calls that write markup, make requests
or keep data, and no address that is not the repo's own link.
"""
import os
import re

import pytest

import web_support as ws

WEB = ws.WEB
INDEX = (WEB / "index.html").read_text(encoding="utf-8")
CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'none'; base-uri 'none'; form-action 'none'"
OWN_LINK = "https://github.com/andrewgoldsteinnj-code/ai-for-x-backbone"

# Files of the page that are code or text.
PAGE_FILES = ["index.html", "app.js", "priority.js", "sample.js", "style.css", "parity-check.js"]
ALL_TEXT_FILES = PAGE_FILES + ["README.md"]
SCRIPTS_THE_PAGE_LOADS = ["app.js", "priority.js", "sample.js"]

BANNED = [
    r"\.innerHTML", r"\.outerHTML", r"insertAdjacentHTML", r"document\.write", r"createContextualFragment", r"DOMParser",
    r"\beval\s*\(", r"new\s+Function", r"\bimport\s*\(",
    r"\bfetch\s*\(", r"XMLHttpRequest", r"WebSocket", r"sendBeacon", r"postMessage", r"window\.open",
    r"\blocalStorage\b", r"\bsessionStorage\b", r"\bindexedDB\b", r"document\.cookie", r"\bnavigator\b", r"\blocation\b",
    r"\bsetTimeout\b", r"\bsetInterval\b",
]


@pytest.fixture(scope="module")
def page():
    p = ws.Page()
    p.feed(INDEX)
    return p


def test_content_security_policy_forbids_every_request():
    metas = re.findall(r'<meta http-equiv="Content-Security-Policy" content="([^"]*)">', INDEX)
    assert metas == [CSP]


def test_scripts_and_styles_are_all_local_files(page):
    assert page.style_tags == 0 and page.inline_style == 0
    assert page.handlers == []
    assert [s["attrs"].get("src") for s in page.scripts] == ["priority.js", "sample.js", "app.js"]
    assert all(s["body"].strip() == "" for s in page.scripts)
    assert [(link.get("rel"), link.get("href")) for link in page.links] == [("stylesheet", "style.css")]
    for name in ("priority.js", "sample.js", "app.js", "style.css"):
        assert (WEB / name).is_file()
    assert "javascript:" not in INDEX.lower()


def test_the_only_link_out_is_the_repo(page):
    assert page.anchors == [OWN_LINK]


@pytest.mark.parametrize("name", PAGE_FILES)
def test_no_address_in_the_page_files_except_the_repo_link(name):
    text = (WEB / name).read_text(encoding="utf-8")
    found = re.findall(r"https?:[^\s\"'<>)]*", text)
    allowed = [OWN_LINK] if name == "index.html" else []
    assert found == allowed


@pytest.mark.parametrize("name", SCRIPTS_THE_PAGE_LOADS)
@pytest.mark.parametrize("pattern", BANNED)
def test_scripts_do_not_call_what_the_policy_forbids(name, pattern):
    text = (WEB / name).read_text(encoding="utf-8")
    assert re.search(pattern, text) is None, f"{name} uses {pattern}"


def test_page_script_puts_text_in_with_text_nodes_only():
    text = (WEB / "app.js").read_text(encoding="utf-8")
    assert "textContent" in text and "append(" in text and "setAttribute" in text
    # el() is the one place a node is built, and it never takes markup.
    assert "createElement" in text and "innerHTML" not in text


def test_ids_are_unique_and_every_id_the_script_asks_for_exists(page):
    assert len(page.ids) == len(set(page.ids))
    js = (WEB / "app.js").read_text(encoding="utf-8")
    asked = set(re.findall(r'\$\("([a-z-]+)"\)', js))
    asked |= set(re.findall(r'"(w-[a-z-]+)"', js)) | set(re.findall(r'"(fill-[a-z]+)"', js))
    assert {"industry", "score", "place", "signals", "compare", "ranking", "reset", "industry-note"} <= asked
    assert asked <= set(page.ids), sorted(asked - set(page.ids))


def test_every_control_has_a_label_and_every_button_has_text(page):
    for tag, a in page.controls:
        assert a.get("id") in page.labels_for | page.wrapped or "aria-label" in a, (tag, a)
    assert page.labels_for <= set(page.ids)
    assert all(b["text"].strip() for b in page.buttons)
    assert all(b["id"] for b in page.buttons)


def test_the_page_says_what_it_is_and_what_it_is_not():
    flat = re.sub(r"\s+", " ", INDEX)
    for phrase in [
        "every industry and number here is made up",
        "No server runs, nothing leaves your browser",
        "a JavaScript copy of the scoring rule",
        "kept honest by a test that runs both on the same industries",
        "not the Python itself",
        "It does not read Census or O*NET data",
        "are this page's own and are not part of the build",
        "a sorting aid, not a measurement (DECISIONS D8)",
        "The build never turns a missing number into 0",
        "Built with Claude Code.",
    ]:
        assert phrase in flat, phrase
    assert "reviewed by" not in flat.lower()


def test_the_page_text_about_the_line_for_a_score_matches_the_build():
    """The page says "fewer than three". The build's number is in workers.py."""
    assert "With fewer than three it gets no score" in re.sub(r"\s+", " ", INDEX)
    assert "needs at least" in (WEB / "app.js").read_text(encoding="utf-8")
    if ws.NODE:
        assert ws.js_constants()["min"] == 3


def test_decisions_the_page_points_to_exist():
    decisions = (ws.ROOT / "DECISIONS.md").read_text(encoding="utf-8")
    for number in (4, 8):
        assert f"DECISIONS D{number}" in INDEX
        assert re.search(rf"^## D{number}[: ]", decisions, re.M), number
    assert re.search(r"^## D11[: ]", decisions, re.M)


def test_controls_start_the_way_the_build_handles_a_gap(page):
    """The build skips a missing number. The page must open that way, with nothing marked."""
    assert page.checked["fill-skip"] is True and page.checked["fill-zero"] is False
    for box in ("w-ai-use", "w-small", "w-older", "w-self"):
        assert page.checked[box] is False
    skip, zero = (INDEX[INDEX.index(f'id="{i}"'):].split("</label>")[0] for i in ("fill-skip", "fill-zero"))
    assert "(what the build does)" in skip and "(what the build never does)" in zero


@pytest.mark.parametrize("name", ALL_TEXT_FILES)
def test_plain_ascii_and_no_dashes_in_the_page_files(name):
    raw = (WEB / name).read_bytes()
    assert raw.isascii(), name
    text = raw.decode("ascii")
    assert "\u2014" not in text and "\u2013" not in text, name
    assert not re.search(r"\w\s--\s\w", text), name


def test_sample_js_loads_in_node_when_available():
    if ws.NODE is None:
        pytest.skip("node is not installed")
    assert len(ws.js_sample()["industries"]) == 12


def test_node_is_present_in_ci():
    if os.environ.get("CI"):
        assert ws.NODE, "CI must have node, or the parity tests would be skipped without anyone noticing"
