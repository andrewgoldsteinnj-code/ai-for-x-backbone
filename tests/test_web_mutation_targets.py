"""The deliberate-edit experiment (scripts/mutate_web_copy.py) must still apply to the files of web/.

The experiment itself takes minutes, so it is not part of the test run. This keeps it from rotting:
every edit has to find its text exactly once, and the list of harmless edits has to name real edits.
"""
import importlib.util

import web_support as ws

spec = importlib.util.spec_from_file_location("mutate_web_copy", ws.ROOT / "scripts" / "mutate_web_copy.py")
mutate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mutate)


def test_every_edit_applies_exactly_once():
    for name, target, old, new in mutate.EDITS:
        source = (ws.ROOT / "web" / target).read_text(encoding="utf-8")
        assert source.count(old) == 1, name
        assert old != new, name
        assert mutate.apply(source, old, new) != source, name


def test_edit_names_are_unique_and_the_harmless_list_is_real():
    names = [edit[0] for edit in mutate.EDITS]
    assert len(names) == len(set(names))
    assert set(mutate.EQUIVALENT) <= set(names)
    assert all(reason.strip() for reason in mutate.EQUIVALENT.values())


def test_the_experiment_covers_every_file_the_page_loads():
    targets = {edit[1] for edit in mutate.EDITS}
    assert targets == {"priority.js", "app.js", "index.html", "sample.js"}


def test_a_broken_test_run_does_not_count_as_a_catch():
    """The first time this kind of experiment ran elsewhere, a test that crashed on its own was counted as catching every edit."""
    name, kind = mutate.first_failure("FAILED tests/test_web_parity.py::test_a[1] - ValueError: Circular reference detected")
    assert (name, kind) == ("test_a[1]", "ValueError")
    assert kind not in mutate.CATCHES
    for line in (
        "FAILED tests/test_web_parity.py::test_a[1] - AssertionError: 3 differences",
        "FAILED tests/test_web_render.py::test_b[F] - subprocess.CalledProcessError: Command returned non-zero exit status 1.",
        "FAILED tests/test_web_render.py::test_c - RuntimeError: the page script stopped: boom",
        "FAILED tests/test_web_parity.py::test_d - assert [True, False] == [True, True]",
    ):
        assert mutate.first_failure(line)[1] in mutate.CATCHES
    assert mutate.first_failure("no failure line here") == ("the run failed", "")
