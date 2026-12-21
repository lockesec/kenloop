"""Did the teaching hold (`ken held`), which few recalls open a session (`ken due --warmup`), and a doctor
that speaks for the study record alone (`ken doctor --study`)."""
import json

import pytest

from kenloop import journal as JN
from kenloop.core import learn as L
from kenloop.core import reviews as RV

from conftest import run


@pytest.fixture
def t(cfg, home):
    L.plan(cfg, "t")
    (home / "topics" / "t" / "syllabus.md").write_text(
        "## Concepts\n" + "".join(f"- a :: A{i} :: x\n" for i in range(4)) + "- b :: B0 :: x\n- b :: B1 :: x\n")
    L.sync(cfg, "t", quiet=True)
    return cfg


def _on(mp, day):
    mp.setenv("KENLOOP_TODAY", day)


def test_warmup_takes_the_most_forgotten_first_and_mixes_domains(t, monkeypatch):
    _on(monkeypatch, "2030-01-01")
    for c in ("a:a0", "a:a1", "a:a2", "b:b0"):
        L.taught(t, "t", c, quiet=True)
    L.record(t, "t", "b:b1", "ok", quiet=True)
    _on(monkeypatch, "2030-03-01")
    d = RV.warmup_data(t, "t", 3)
    assert [x["concept"] for x in d["warmup"]] == ["a:a0", "b:b0", "a:a1"]     # by date and id: a0, a1, a2
    assert (d["due"], d["waiting"]) == (5, 2) and d["warmup"][0]["recall_pct"] is None
    last = RV.warmup_data(t, "t", 5)["warmup"]
    assert {x["concept"]: x["recall_pct"] for x in last}["b:b1"] < 90           # recalled once, fading


def test_warmup_never_asks_cold_what_must_be_taught_again(t, monkeypatch, capsys, home):
    _on(monkeypatch, "2030-01-01")
    L.record(t, "t", "a:a0", "partial", piece="the second half", quiet=True)
    L.taught(t, "t", "a:a1", quiet=True)
    _on(monkeypatch, "2030-01-03")
    d = RV.warmup_data(t, "t", 4)
    assert [x["concept"] for x in d["warmup"]] == ["a:a1"]
    assert d["reteach"] == [{"concept": "a:a0", "date": "2030-01-01", "piece": "the second half"}]
    code, out = run(home, "due", "t", "--warmup", capsys=capsys)
    assert code == 0 and "teach again first, do not ask cold: a:a0 (missing: the second half)" in out.out
    code, out = run(home, "due", "t", "--warmup", "1", "--json", capsys=capsys)
    assert json.loads(out.out)["topic"] == "t"


def test_warmup_is_for_one_topic(home, t, capsys):
    assert run(home, "due", "--warmup", capsys=capsys)[0] == 64


def test_held_reads_the_first_cold_answer_on_a_later_day(t, monkeypatch):
    _on(monkeypatch, "2030-01-30")
    for c in ("a:a0", "a:a1", "a:a2", "b:b0"):
        L.taught(t, "t", c, quiet=True)
    L.record(t, "t", "a:a0", "miss", quiet=True)                   # the day it was taught: a repeat, not cold
    _on(monkeypatch, "2030-01-31")
    L.record(t, "t", "a:a0", "ok", quiet=True)
    L.record(t, "t", "a:a1", "ok", hint_depth=1, quiet=True)       # hinted: it did not hold
    L.record(t, "t", "b:b1", "ok", quiet=True)                     # never taught: not counted
    _on(monkeypatch, "2030-02-06")
    L.record(t, "t", "a:a0", "miss", quiet=True)                   # a later answer changes nothing
    L.record(t, "t", "a:a2", "ok", quiet=True)                     # 7 days on
    d = JN.held_data(t)
    assert (d["taught"], d["held"], d["of"], d["waiting"]) == (4, 2, 3, 1)
    assert {x["gap"]: (x["held"], x["of"]) for x in d["by_gap"]} == {
        "1 day": (1, 2), "2-6 days": (0, 0), "7-29 days": (1, 1), "30+ days": (0, 0)}
    assert d["by_month"] == [{"month": "2030-01", "held": 2, "of": 3}]


def test_held_puts_the_felt_score_beside_the_next_cold_answer(t, monkeypatch):
    _on(monkeypatch, "2030-01-01")
    L.taught(t, "t", "a:a0", quiet=True)
    JN.close(t, "t", three=["x"], perceived="5", ideas=["a:a0", "a:a1"])
    assert JN.held_data(t)["by_felt"] == []
    _on(monkeypatch, "2030-01-03")
    L.record(t, "t", "a:a0", "partial", quiet=True)
    assert JN.held_data(t)["by_felt"] == [{"felt": 5, "held": 0, "of": 1}]


def test_the_felt_score_follows_an_idea_moved_to_another_topic(t, home, monkeypatch, capsys):
    """Dropped, the moved ideas were the ones that failed, so the felt scores read better than they were."""
    _on(monkeypatch, "2030-01-01")
    L.plan(t, "deep")
    (home / "topics" / "deep" / "syllabus.md").write_text("## Concepts\n- d :: D0 :: x\n")
    L.sync(t, "deep", quiet=True)
    L.taught(t, "t", "a:a0", quiet=True)
    JN.close(t, "t", three=["x"], perceived="4", ideas=["a:a0"])
    assert run(home, "move", "t", "a:a0", "deep", capsys=capsys)[0] == 0
    _on(monkeypatch, "2030-01-09")
    cid = next(c for c in L.load_state(t, "deep")["concepts"] if c.endswith(":a0"))
    L.record(t, "deep", cid, "partial", quiet=True)
    for topic in (None, "t"):
        assert JN.held_data(t, topic)["by_felt"] == [{"felt": 4, "held": 0, "of": 1}]
    with (home / "topics" / "deep" / "log.jsonl").open("a") as f:
        f.write("{broken\n")
    d = JN.held_data(t, "t")                      # the topic asked about reads clean; the one it moved to does not
    assert d["code"] == 2 and d["damaged"] == ["deep: 1 log problem(s)"]


def test_one_answer_counts_once_in_the_felt_table_for_the_latest_close(t, monkeypatch):
    for day, felt in (("2030-01-01", "4"), ("2030-01-03", "2")):
        _on(monkeypatch, day)
        L.taught(t, "t", "a:a0", quiet=True)
        JN.close(t, "t", three=["x"], perceived=felt, ideas=["a:a0"])
    _on(monkeypatch, "2030-01-09")
    L.record(t, "t", "a:a0", "ok", quiet=True)
    assert JN.held_data(t, "t")["by_felt"] == [{"felt": 2, "held": 1, "of": 1}]


def test_held_with_nothing_asked_yet_says_not_measured(t, home, capsys):
    L.taught(t, "t", "a:a0", quiet=True)
    code, out = run(home, "held", "t", capsys=capsys)
    assert code == 0 and "not measured" in out.out and "0 of 0" not in out.out


def test_held_says_when_a_log_could_not_be_read_in_full(t, home, capsys):
    with open(home / "topics" / "t" / "log.jsonl", "a") as f:
        f.write("{broken\n")
    code, out = run(home, "held", capsys=capsys)
    assert code == 2 and "NOT EVALUABLE in full" in out.out


def test_doctor_study_leaves_the_job_search_out_and_still_sees_study_damage(t, home, capsys):
    role = home / "roles" / "acme-dev"
    role.mkdir(parents=True)
    (role / "meta.json").write_text("{broken")
    assert run(home, "doctor", capsys=capsys)[0] == 2
    code, out = run(home, "doctor", "--study", capsys=capsys)
    assert code == 0 and "the job search was not checked (--study)" in out.out
    with open(home / "topics" / "t" / "log.jsonl", "a") as f:
        f.write("{broken\n")
    assert run(home, "doctor", "--study", capsys=capsys)[0] == 2
