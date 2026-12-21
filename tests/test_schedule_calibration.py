"""`ken calibration` checks the schedule's predicted recall against what happened."""
import datetime as dt

from kenloop.core import fsrs
from kenloop.core import learn as L
from kenloop.core import reviews as RV

from conftest import at, make_topic, run


def test_update_returns_the_prediction_it_scheduled_from():
    c: dict = {}
    assert fsrs.update(c, fsrs.GOOD, dt.date(2030, 3, 1)) is None            # first review: no prediction
    assert fsrs.update(c, fsrs.GOOD, dt.date(2030, 3, 1)) is None            # same day again: none either
    s, prev = c["stability"], dt.date.fromisoformat(c["last_review"])
    r = fsrs.update(c, fsrs.AGAIN, dt.date(2030, 3, 9))
    assert r == fsrs.retrievability(s, (dt.date(2030, 3, 9) - prev).days) and 0 < r < 1


def _answers(cfg, home, monkeypatch, slug, results):
    make_topic(cfg, home, slug, ["d :: c :: x"])
    for day, res in results:
        at(monkeypatch, day)
        L.record(cfg, slug, "d:c", res, quiet=True)


def test_collecting_predictions_leaves_the_replayed_state_unchanged(cfg, home, monkeypatch):
    _answers(cfg, home, monkeypatch, "t", [("2030-03-01", "ok"), ("2030-03-04", "miss"), ("2030-03-09", "ok")])
    state = L.load_state(cfg, "t")
    got: list = []
    assert L.replay(cfg, "t", state, got) == L.replay(cfg, "t", state)
    assert [ok for _r, ok in got] == [False, True] and all(0 < r < 1 for r, _ok in got)


def test_the_view_pools_every_topic_and_says_too_few(cfg, home, monkeypatch, capsys):
    _answers(cfg, home, monkeypatch, "a", [("2030-03-01", "ok"), ("2030-03-04", "ok")])
    _answers(cfg, home, monkeypatch, "b", [("2030-03-01", "ok"), ("2030-03-05", "miss"), ("2030-03-08", "ok")])
    _, out = run(home, "calibration", "a", capsys=capsys)
    assert "a: 1 review(s)" in out.out and "all topics: 3 review(s)" in out.out
    assert f"3 review(s): too few for a verdict on the schedule (needs {RV.SCHED_MIN})" in out.out
    assert "MISCALIBRATED" not in out.out


def test_a_verdict_both_ways_once_there_are_enough(cfg, home, monkeypatch, capsys):
    monkeypatch.setattr(RV, "SCHED_MIN", 1)
    _answers(cfg, home, monkeypatch, "held", [("2030-03-01", "ok"), ("2030-03-02", "ok")])
    _, out = run(home, "calibration", "held", capsys=capsys)
    assert "within 0.1 of what happened in every bin" in out.out          # predicted ~0.97, recalled 1.0
    _answers(cfg, home, monkeypatch, "lost", [("2030-03-01", "ok"), ("2030-03-02", "miss"),
                                               ("2030-03-03", "miss")])
    _, out = run(home, "calibration", "held", capsys=capsys)
    assert "MISCALIBRATED" in out.out and "recalled 0.33" in out.out


def test_a_topic_without_a_prediction_says_so_not_zero(cfg, home, monkeypatch, capsys):
    _answers(cfg, home, monkeypatch, "t", [("2030-03-01", "ok")])
    _, out = run(home, "calibration", "t", capsys=capsys)
    assert "t: no review the schedule made a prediction for yet" in out.out
    assert "0 review(s): too few" in out.out


def test_an_unreadable_log_makes_the_schedule_not_evaluable(cfg, home, monkeypatch, capsys):
    monkeypatch.setattr(RV, "SCHED_MIN", 1)
    _answers(cfg, home, monkeypatch, "t", [("2030-03-01", "ok"), ("2030-03-03", "ok")])
    _answers(cfg, home, monkeypatch, "u", [("2030-03-04", "ok")])    # later: an earlier "today" makes t's row future-dated
    with (home / "topics" / "u" / "log.jsonl").open("a") as f:
        f.write("GARBAGE\n")
    _, out = run(home, "calibration", "t", capsys=capsys)
    assert "NOT EVALUABLE for 1 topic(s) whose log could not be read: u (" in out.out
    assert "within 0.1" not in out.out and "MISCALIBRATED" not in out.out


def test_calibration_is_not_evaluable_when_another_topic_cannot_be_read(cfg, home, monkeypatch, capsys):
    _answers(cfg, home, monkeypatch, "t", [("2030-03-01", "ok")])
    L.record(cfg, "t", "d:c", "ok", confidence="high", quiet=True)
    make_topic(cfg, home, "u", ["d :: e :: x"])
    at(monkeypatch, "2030-03-05")
    L.record(cfg, "t", "d:c", "ok", confidence="high", quiet=True)
    assert run(home, "calibration", "t", capsys=capsys)[0] == 0
    with (home / "topics" / "u" / "log.jsonl").open("a") as f:
        f.write("{broken\n")
    code, out = run(home, "calibration", "t", capsys=capsys)
    assert code == 2 and "NOT EVALUABLE for 1 topic(s)" in out.out
