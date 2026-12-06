""""weak means it's been tested and is weak." A concept ken has
seen but the learner has not yet been TESTED on (a check inside a teaching block, a same-day
repeat after teaching) is new to the learner, so its badge is new, not weak."""
import pytest

from kenloop.core import learn as L

from conftest import run


@pytest.fixture
def t(cfg, home):
    L.plan(cfg, "t")
    (home / "topics" / "t" / "syllabus.md").write_text("## Concepts\n- d :: c0 :: x\n")
    L.sync(cfg, "t", quiet=True)
    return home


def c0(cfg):
    return L.load_state(cfg, "t")["concepts"]["d:c0"]


def test_a_check_inside_teaching_leaves_the_badge_new(cfg, t):
    L.record(cfg, "t", "d:c0", "partial", mode="learn", quiet=True)
    assert c0(cfg)["attempts"] == 1 and L.badge(c0(cfg)) == "new"


def test_a_same_day_repeat_after_teaching_is_not_a_test(cfg, t):
    L.taught(cfg, "t", "d:c0", quiet=True)
    L.record(cfg, "t", "d:c0", "miss", quiet=True)
    assert L.badge(c0(cfg)) == "new"


def test_a_cold_test_that_misses_is_weak(cfg, t, monkeypatch):
    L.taught(cfg, "t", "d:c0", quiet=True)
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-21")
    L.record(cfg, "t", "d:c0", "miss", quiet=True)
    assert L.badge(c0(cfg)) == "weak"
    assert run(t, "rebuild", "t", "--check")[0] == 0


def test_state_from_before_the_tested_count_reads_as_before(cfg, t):
    assert L.badge({"attempts": 2, "streak": 0}) == "weak"
    assert L.badge({"attempts": 2, "tested": 0, "streak": 0}) == "new"
