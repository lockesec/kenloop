"""Teach mode in the record, `ken session`, tutor notes, `talk` without the dialogue
method unless asked (tutor notes leaked into syllabi and scouts)."""
import pytest

from kenloop import session as SS
from kenloop.core import learn as L
from kenloop.core import onramp as O
from kenloop.core.errors import UsageError

from conftest import make_topic, rows, run, session

SYL = """# T

## Path

0. **ground** — what you bring
1. **workloads** — kinds of task

## Concepts
- workloads :: Embeddings :: text becomes vectors :: before:workloads:extraction
- workloads :: Extraction :: fields from documents :: intent:pass
"""


@pytest.fixture
def t(cfg, home):
    L.plan(cfg, "t", outlets=("career",))
    (home / "topics" / "t" / "syllabus.md").write_text(SYL)
    L.sync(cfg, "t", quiet=True)
    return cfg


def test_taught_is_recorded_and_earns_nothing(t, home):
    assert run(home, "taught", "t", "workloads:embeddings", "--note", "tokens, vectors, cosine")[0] == 0
    row = rows(home, "t")[-1]
    assert (row["mode"], row["result"], row["note"]) == ("teach", "ok", "tokens, vectors, cosine")
    c = L.load_state(t, "t")["concepts"]["workloads:embeddings"]
    assert c["taught"] == 1 and c["last_taught"] == "2030-03-20"
    assert not c.get("attempts") and not c.get("streak") and not c.get("correct_days") and not c.get("interval")
    assert c["due"] == "2030-03-21"          # no credit, but the first cold recall is tomorrow


def test_a_quiz_after_teaching_the_same_day_is_a_repeat_not_credit(t, home):
    L.taught(t, "t", "workloads:embeddings", quiet=True)
    L.record(t, "t", "workloads:embeddings", "ok", quiet=True)
    c = L.load_state(t, "t")["concepts"]["workloads:embeddings"]
    assert c.get("repeats") == 1 and not c.get("streak") and not c.get("correct_days")


def test_replay_agrees_with_record_for_teach_rows(t):
    L.taught(t, "t", "workloads:embeddings", quiet=True)
    assert L.audit(t, "t", L.load_state(t, "t"))[0] == []        # no drift between record and replay


def test_a_taught_concept_counts_as_touched_and_moves_the_on_ramp_on(t):
    O.place(t, "t", start=1)
    assert O.next_step(t, "t")[0][2] == "workloads:embeddings"
    L.taught(t, "t", "workloads:embeddings", quiet=True)
    assert O.next_step(t, "t")[0][2] == "workloads:extraction"


def test_talk_prints_the_dialogue_method_only_when_asked(t, home, capsys):
    run(home, "talk", "t", "workloads:embeddings")
    plain = capsys.readouterr().out
    run(home, "talk", "t", "workloads:embeddings", "--protocol")
    graded = capsys.readouterr().out
    assert "No explaining before you have tried" not in plain and "ken taught t workloads:embeddings" in plain
    assert "No explaining before you have tried" in graded


def test_notes_are_dated_per_topic_and_for_the_learner(t, home):
    run(home, "note", "t", "the fuzzy-hash analogy for embeddings landed")
    run(home, "note", "--learner", "works in security; lead with the attacker's view")
    assert "## 2030-03-20\n- the fuzzy-hash analogy" in (home / "topics" / "t" / "tutor.md").read_text()
    assert "lead with the attacker's view" in (home / "learner.md").read_text()
    assert SS.last_notes(home / "topics" / "t" / "tutor.md") == ["2030-03-20: the fuzzy-hash analogy for embeddings landed"]
    with pytest.raises(UsageError):
        SS.note(t, None, "no topic and not --learner")


def test_session_shows_what_a_tutor_needs_to_pick_a_mode(t, home, capsys):
    run(home, "settings", "t", "--intent", "understand", "--depth", "mechanism")
    run(home, "place", "t", "--start", "0")
    run(home, "note", "t", "lead with security analogies")
    code, d = session(home, capsys, "t")
    assert code == 0
    assert (d["intent"], d["intent_differs"], d["depth"]) == ("understand", 1, "mechanism")
    m = d["in_play"]["mode"]
    assert (m["name"], m["concept"], m["height"], m["label"], m["depth"], m["intent"]) == \
        ("teach", "workloads:embeddings", 0, "new", "mechanism", "understand")
    assert d["scale"]["start"] == 0 and d["scale"]["chosen"]
    assert d["tutor_notes"][-1].endswith("lead with security analogies")
    assert d["next"]["argv"][0] == "ken" and d["next"]["argv"][1] != "ken"


def test_every_learner_note_shows_but_only_the_last_topic_notes(t, home, capsys):
    for i in range(5):
        run(home, "note", "t", f"topic note {i}")
        run(home, "note", "--learner", f"learner fact {i}")
    d = session(home, capsys, "t")[1]
    assert [x.split(": ", 1)[1] for x in d["learner_notes"]] == [f"learner fact {i}" for i in range(5)]
    assert [x.split(": ", 1)[1] for x in d["tutor_notes"]] == [f"topic note {i}" for i in (2, 3, 4)]


def test_a_teaching_day_reads_as_teaching_not_recall(t, home, capsys):
    """Right after `ken taught`, session said `mode: recall, open with cold recall` and
    `next here: ken talk` for a concept whose first recall is tomorrow."""
    L.taught(t, "t", "workloads:embeddings", quiet=True)
    capsys.readouterr()
    SS.session(t, "t")
    out = capsys.readouterr().out
    assert "taught today: workloads:embeddings; first cold recall 2030-03-21" in out
    assert "open with cold recall" not in out
    next_line = next(ln for ln in out.splitlines() if "next here:" in ln)
    assert "workloads:embeddings" not in next_line.split("(")[0]     # not offered again today
    assert run(home, "next", "--topic", "t")[0] == 0
    cmd, _, why = capsys.readouterr().out.partition(" \u2014 ")
    assert "workloads:embeddings" not in cmd and "taught today: workloads:embeddings" in why


def test_a_concept_taught_on_an_earlier_day_still_opens_with_recall(t, home, capsys):
    """The other direction: once the teaching day is over, recall is the move again."""
    L.taught(t, "t", "workloads:embeddings", quiet=True)
    import kenloop.core.home as H
    real = H.today
    H.today = lambda: real() + __import__("datetime").timedelta(days=1)
    try:
        capsys.readouterr()
        SS.session(t, "t")
        out = capsys.readouterr().out
    finally:
        H.today = real
    assert "taught today" not in out


CERT_SYL = """# C

## Concepts
- d1 :: Fairness :: describe fairness considerations
- d1 :: Attention :: how attention weighs tokens :: scope:depth
"""


def _cert(cfg, home, slug, origin):
    L.plan(cfg, slug, outlets=("career",))
    (home / "topics" / slug / "syllabus.md").write_text(CERT_SYL)
    conf = L.load_config(cfg, slug)
    conf["origin"] = origin
    L.save_config(cfg, slug, conf)
    L.sync(cfg, slug, quiet=True)


def test_a_cert_topic_set_to_understand_warns_exam_readiness_is_unmeasured(t, home, capsys):
    """ai-901 ran on understand/mechanism for a month; recalls graded
    depth the exam never asks, and nothing said exam readiness was not being measured."""
    _cert(t, home, "c", "Certification")
    run(home, "settings", "c", "--intent", "understand", "--depth", "mechanism")
    capsys.readouterr()
    SS.session(t, "c")
    out = capsys.readouterr().out
    assert "exam readiness NOT MEASURED: 1 exam-scope concept(s) set to understand/mechanism" in out
    assert "scope:depth" in out and "intent pass" in out
    run(home, "settings", "c", "--intent", "pass", "--depth", "exam")
    capsys.readouterr()
    SS.session(t, "c")
    assert "exam readiness NOT MEASURED" not in capsys.readouterr().out      # the depth line is scope:depth: fine


def test_a_curiosity_topic_set_to_understand_never_warns(t, home, capsys):
    _cert(t, home, "k", "")
    run(home, "settings", "k", "--intent", "understand", "--depth", "mechanism")
    capsys.readouterr()
    SS.session(t, "k")
    assert "exam readiness" not in capsys.readouterr().out


# --- the record refuses mode teach -------------------------------------------------------------------

def test_record_refuses_mode_teach(cfg, home):
    import pytest
    from kenloop.core.errors import UsageError
    make_topic(cfg, home, "net", ["a :: one :: x"])
    with pytest.raises(UsageError, match="taught"):
        L.record(cfg, "net", "a:one", "ok", mode="teach", quiet=True)



def test_session_json_says_a_lost_log_instead_of_reading_as_nothing_recorded(cfg, home, capsys):
    """With log.jsonl deleted, session said code 0 and 'nothing recorded yet' while mastery exited 3."""
    make_topic(cfg, home, "z", ["d :: a :: x"])
    L.record(cfg, "z", "d:a", "ok", quiet=True)
    (home / "topics" / "z" / "log.jsonl").unlink()
    code, d = session(home, capsys, "z")
    assert code == d["code"] == 3 and d["log"]["drift"] == ["d:a"]
