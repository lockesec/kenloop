"""Found while using it: a taught concept is brought back for a cold recall.

Teaching earns no credit, and a say-back right after it is not evidence. Credit comes from a cold
recall on a later day. But `taught` set no schedule and `due` listed only concepts with attempts,
so a taught concept fell out of every list: measured in a real study home, 5 of 6 taught concepts
had never been recalled 2-7 days on. Now teaching schedules the first cold recall for tomorrow,
still with no credit, and `due` lists it.
"""
import pytest

from kenloop.core import learn as L
from kenloop.core import reviews as R
from kenloop.core import height as HT

from conftest import at, make_topic, run


@pytest.fixture
def t(cfg, home):
    L.plan(cfg, "t")
    (home / "topics" / "t" / "syllabus.md").write_text("## Concepts\n- d :: c0 :: x\n- d :: c1 :: y\n")
    L.sync(cfg, "t", quiet=True)
    return home


def c0(cfg):
    return L.load_state(cfg, "t")["concepts"]["d:c0"]


def due_ids(cfg):
    return [cid for cid, _ in R.due_list(cfg, "t")]


def test_teaching_schedules_a_cold_recall_tomorrow_with_no_credit(cfg, t, monkeypatch):
    L.taught(cfg, "t", "d:c0", quiet=True)
    c = c0(cfg)
    assert c["due"] == "2030-03-21" and not c.get("attempts") and not c.get("streak")
    assert not c.get("interval"), "no credit: a first look, not a learned interval"
    assert "d:c0" not in due_ids(cfg)                                  # not today: it was just taught
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-21")
    assert due_ids(cfg) == ["d:c0"]                                    # tomorrow it opens the session
    L.record(cfg, "t", "d:c0", "ok", qtype="recall", confidence="med", quiet=True)
    c = c0(cfg)
    assert c["streak"] == 1 and c["correct_days"] == ["2030-03-21"]    # the cold recall is the credit
    assert c["due"] > "2030-03-21" and c.get("interval")               # and FSRS takes over from here


def test_a_same_day_answer_after_teaching_stays_uncredited_and_keeps_tomorrow(cfg, t):
    L.taught(cfg, "t", "d:c0", quiet=True)
    L.record(cfg, "t", "d:c0", "ok", quiet=True)
    c = c0(cfg)
    assert c.get("repeats") == 1 and not c.get("streak") and c["due"] == "2030-03-21"


def test_reteaching_does_not_move_an_existing_schedule(cfg, t, monkeypatch):
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-10")
    L.record(cfg, "t", "d:c0", "ok", quiet=True)
    due = c0(cfg)["due"]
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-11")
    L.taught(cfg, "t", "d:c0", quiet=True)
    assert c0(cfg)["due"] == due


def test_a_concept_taught_days_ago_and_never_recalled_is_due_now(cfg, t, monkeypatch):
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-13")
    L.taught(cfg, "t", "d:c0", quiet=True)
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-20")
    assert due_ids(cfg) == ["d:c0"]
    assert run(t, "rebuild", "t", "--check")[0] == 0                   # replay applies the same rule


def test_untaught_and_unattempted_concepts_are_not_due(cfg, t):
    assert due_ids(cfg) == []


def test_taught_says_when_the_recall_comes(cfg, t, capsys):
    L.taught(cfg, "t", "d:c0")
    assert "cold recall due 2030-03-21" in capsys.readouterr().out


def test_reteaching_a_concept_already_due_moves_its_cold_recall_to_tomorrow(cfg, t, monkeypatch):
    """Due 11-28, re-taught 11-30, and taught still said
    'cold recall due 2026-11-28'. A recall the same day as the teaching is a repeat, so the cold
    recall is the day after the teaching. Both readers (taught, the printout) follow the state."""
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-10")
    L.taught(cfg, "t", "d:c0", quiet=True)                               # due 03-11, never recalled
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-20")
    assert due_ids(cfg) == ["d:c0"]
    L.taught(cfg, "t", "d:c0")
    assert c0(cfg)["due"] == "2030-03-21" and "d:c0" not in due_ids(cfg)
    assert run(t, "rebuild", "t", "--check")[0] == 0                   # replay applies the same rule


def test_reteaching_on_the_due_day_itself_also_moves_it(cfg, t, monkeypatch, capsys):
    L.taught(cfg, "t", "d:c0", quiet=True)                               # due 03-21
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-21")
    L.taught(cfg, "t", "d:c0")
    assert "cold recall due 2030-03-22" in capsys.readouterr().out


# --- teaching keeps the real last review and schedules the cold recall -------------------------------

def test_teaching_an_overdue_concept_keeps_its_real_last_review(cfg, home, monkeypatch):
    """Taught on an overdue concept moved `due` without `interval`, so every reader that took
    last review = due - interval got a date that never happened (and FSRS a wrong elapsed time)."""
    make_topic(cfg, home, "net", ["a :: one :: x", "a :: two :: y"])
    for d in ("2030-01-01", "2030-01-05"):
        at(monkeypatch, d)
        for c in ("a:one", "a:two"):
            L.record(cfg, "net", c, "ok", quiet=True)
    at(monkeypatch, "2030-06-01")                      # long overdue
    L.taught(cfg, "net", "a:one", quiet=True)
    assert HT.recall_now(cfg, "net", "a:one")[1] == "2030-01-05"
    at(monkeypatch, "2030-06-02")
    for c in ("a:one", "a:two"):
        L.record(cfg, "net", c, "ok", quiet=True)
    cs = L.load_state(cfg, "net")["concepts"]
    # the teaching earned nothing and moved no clock: the same answers on the same days schedule alike
    assert cs["a:one"]["stability"] == cs["a:two"]["stability"]
    assert cs["a:one"]["interval"] == cs["a:two"]["interval"]


def test_taught_help_says_the_cold_recall_is_scheduled(home, capsys):
    """`taught --help` said 'no schedule'; taught schedules the first cold recall."""
    import argparse
    from kenloop import cli
    subs = [a for a in cli.build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    listing = [c.help for s in subs for c in s._choices_actions if c.dest == "taught"][0]
    assert "no schedule" not in listing and "cold" in listing


def test_a_taught_concept_due_for_its_first_recall_is_due_in_quiz_order_too(cfg, home, monkeypatch):
    """Due listed a taught concept on its first cold recall day; quiz ranked it with the
    never-studied ones (its rule read attempts only) and `fresh` counted it as never studied."""
    from kenloop.core import quiz as QZ
    from kenloop import loop
    make_topic(cfg, home, "v", ["a :: Alpha :: x", "b :: Beta :: y"])
    (home / "topics" / "v" / "questions.md").write_text(
        "## a:alpha\n### Q: q1\n- **A:** a\n- **Type:** recall\n- **Ref:** r\n\n"
        "## b:beta\n### Q: q2\n- **A:** b\n- **Type:** recall\n- **Ref:** r\n")
    at(monkeypatch, "2030-01-01")
    L.taught(cfg, "v", "b:beta", quiet=True)
    at(monkeypatch, "2030-01-02")
    state = L.load_state(cfg, "v")
    assert [cid for cid, _c in L.due_list(cfg, "v")] == ["b:beta"]
    assert QZ.select(state, n=2, bank_=L.load_bank(cfg, "v"))[0] == "b:beta"
    fresh = next(r for r in loop.evaluate(cfg) if r["rule"] == "fresh")
    assert fresh["detail"].startswith("1 banked")         # alpha only: beta was taught

