"""Found in use (2026-11-10): a cold miss was only rescheduled as another cold recall the next day,
with nothing to teach it in between. The learner: "if its just back tomorrow when am i supposed to
learn it? a cold miss -> cold miss makes no sense".

Now a miss marks the concept re-teach first: `due` says so, and teaching it sets the next cold recall
for the day after the teaching. An unaided right answer clears the mark; a partial does not set it.

Found in use (2026-11-11): four partials each lacked a piece (what a management group is for, what
`extend` does), got a few lines of correction and came back cold the next day: the same hole in a
milder form. A partial recorded with `--piece` (what it lacked) is marked re-teach first too; a
partial that is only a slip of wording is recorded without it and just comes back.
"""
import json

import pytest

from kenloop.core import integrity as I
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


def test_a_miss_is_marked_re_teach_first_and_due_says_so(cfg, t, monkeypatch, capsys):
    L.record(cfg, "t", "d:c0", "miss", qtype="recall", confidence="low", quiet=True)
    assert c0(cfg)["reteach"] == "2030-03-20"
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-21")
    (row,) = [r for r in R.due_data(cfg, "t")["topics"][0]["rows"] if r["concept"] == "d:c0"]
    assert row["reteach"] == {"date": "2030-03-20", "piece": None}


def test_teaching_after_a_miss_sets_the_recall_for_the_day_after_the_teaching(cfg, t, monkeypatch):
    L.record(cfg, "t", "d:c0", "miss", qtype="recall", confidence="low", quiet=True)
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-25")                    # taught four days later
    L.taught(cfg, "t", "d:c0", quiet=True)
    c = c0(cfg)
    assert "reteach" not in c and c["due"] == "2030-03-26"
    assert "d:c0" not in [cid for cid, _ in R.due_list(cfg, "t")]       # not asked cold the same day


def test_an_unaided_right_answer_clears_it_and_a_partial_never_sets_it(cfg, t, monkeypatch):
    L.record(cfg, "t", "d:c0", "miss", qtype="recall", confidence="low", quiet=True)
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-22")
    L.record(cfg, "t", "d:c0", "ok", qtype="recall", confidence="med", quiet=True)
    assert "reteach" not in c0(cfg)
    L.record(cfg, "t", "d:c1", "partial", qtype="recall", confidence="med", quiet=True)
    assert "reteach" not in L.load_state(cfg, "t")["concepts"]["d:c1"]


def test_rebuild_from_the_log_gives_the_same_mark(cfg, t):
    L.record(cfg, "t", "d:c0", "miss", qtype="recall", confidence="low", quiet=True)
    before = c0(cfg)["reteach"]
    (cfg.home / "topics" / "t" / "concepts.json").unlink()               # derived state gone: replay the log
    I.rebuild(cfg, "t")
    assert c0(cfg)["reteach"] == before


def test_a_partial_with_a_missing_piece_is_marked_and_due_names_the_piece(cfg, t, monkeypatch, capsys):
    L.record(cfg, "t", "d:c0", "partial", qtype="recall", confidence="med", piece="what flows down", quiet=True)
    c = c0(cfg)
    assert c["reteach"] == "2030-03-20" and c["reteach_piece"] == "what flows down"
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-21")
    (row,) = [r for r in R.due_data(cfg, "t")["topics"][0]["rows"] if r["concept"] == "d:c0"]
    assert row["reteach"] == {"date": "2030-03-20", "piece": "what flows down"}
    L.taught(cfg, "t", "d:c0", quiet=True)
    c = c0(cfg)
    assert "reteach" not in c and "reteach_piece" not in c and c["due"] == "2030-03-22"


def test_a_piece_belongs_to_a_partial_only_and_a_later_miss_drops_it(cfg, t, monkeypatch):
    with pytest.raises(L.UsageError):
        L.record(cfg, "t", "d:c0", "miss", qtype="recall", piece="x", quiet=True)
    with pytest.raises(L.UsageError):
        L.record(cfg, "t", "d:c0", "ok", qtype="recall", piece="x", quiet=True)
    L.record(cfg, "t", "d:c0", "partial", qtype="recall", piece="x", quiet=True)
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-21")
    L.record(cfg, "t", "d:c0", "miss", qtype="recall", confidence="low", quiet=True)
    c = c0(cfg)
    assert c["reteach"] == "2030-03-21" and "reteach_piece" not in c


def test_rebuild_from_the_log_keeps_the_piece(cfg, t):
    L.record(cfg, "t", "d:c0", "partial", qtype="recall", piece="what flows down", quiet=True)
    (cfg.home / "topics" / "t" / "concepts.json").unlink()
    I.rebuild(cfg, "t")
    assert c0(cfg)["reteach_piece"] == "what flows down"


# --- a miss that was taught again reads missed, not fresh --------------------------------------------

def _missed_then_taught(cfg, home, monkeypatch, partial=False):
    make_topic(cfg, home, "net", ["a :: subnetting :: cidr"])
    at(monkeypatch, "2030-01-01")
    L.record(cfg, "net", "a:subnetting", "ok", quiet=True)
    at(monkeypatch, "2030-01-20")
    if partial:
        L.record(cfg, "net", "a:subnetting", "partial", piece="the mask", quiet=True)
    else:
        L.record(cfg, "net", "a:subnetting", "miss", quiet=True)
    L.taught(cfg, "net", "a:subnetting", quiet=True)


def test_a_miss_taught_again_the_same_day_does_not_read_fresh(cfg, home, monkeypatch, capsys):
    """Ok, miss, taught the same day -> mastery read 'recall now 100% (fresh)'; the taught row
    cleared the re-teach mark and the curve reads 1.0 on any review day."""
    _missed_then_taught(cfg, home, monkeypatch)
    band, text = HT.standing(cfg, "net", "a:subnetting")
    assert band == "missed" and "re-taught" in text
    _, out = run(home, "mastery", "net", "--json", capsys=capsys)
    assert all((c["recall"] or {}).get("band") != "fresh" for c in json.loads(out.out)["concepts"])


def test_a_partial_with_a_piece_taught_again_does_not_read_fresh(cfg, home, monkeypatch):
    _missed_then_taught(cfg, home, monkeypatch, partial=True)
    assert HT.standing(cfg, "net", "a:subnetting")[0] == "missed"


def test_the_cold_recall_after_the_re_teach_decides_it(cfg, home, monkeypatch):
    _missed_then_taught(cfg, home, monkeypatch)
    at(monkeypatch, "2030-01-21")
    L.record(cfg, "net", "a:subnetting", "ok", quiet=True)
    assert HT.standing(cfg, "net", "a:subnetting")[0] == "fresh"
    assert not L.load_state(cfg, "net")["concepts"]["a:subnetting"].get("retaught")


def test_a_miss_on_the_cold_recall_after_a_re_teach_is_missed_again(cfg, home, monkeypatch):
    _missed_then_taught(cfg, home, monkeypatch)
    at(monkeypatch, "2030-01-21")
    L.record(cfg, "net", "a:subnetting", "miss", quiet=True)
    band, text = HT.standing(cfg, "net", "a:subnetting")
    assert band == "missed" and "missed on 2030-01-21" in text

