"""Tutor gaps: misses the teaching caused, counted against the tutor and never the learner."""
import json

import pytest

from kenloop import gaps as G
from kenloop.core import learn as L
from kenloop.core.errors import NotEvaluable, UsageError

from conftest import doc_section, make_topic, run, session


@pytest.fixture
def t(cfg, home):
    L.plan(cfg, "t")
    (home / "topics" / "t" / "syllabus.md").write_text("# T\n\n## Concepts\n- d :: Softmax :: scores to shares\n"
                                                        "- d :: Tokens :: text to ids\n")
    L.sync(cfg, "t", quiet=True)
    return cfg


def test_a_gap_is_recorded_and_read_back_beside_what_was_taught(t, home, capsys):
    L.taught(t, "t", "d:softmax", "shares")
    assert run(home, "gap", "t", "d:softmax", "never said the total is per group")[0] == 0
    run(home, "gap", "t", "d:softmax", "led with the formula", "--kind", "order")
    r = G.rows(t)[0]
    assert (r["topic"], r["concept"], r["kind"], r["gap"]) == ("t", "d:softmax", "step", "never said the total is per group")
    d = G.show_data(t, "t")
    assert [(c["concept"], len(c["gaps"])) for c in d["concepts"]] == [("d:softmax", 2)]
    assert (d["total"], d["taught"], d["untaught"]) == (2, 1, 0)


def test_no_gaps_says_so_with_the_denominator(t, home, capsys):
    d = G.show_data(t)
    assert (d["total"], d["taught"], d["code"]) == (0, 0, 0)


def test_a_gap_is_never_evidence_about_the_learner(t):
    G.gap(t, "t", "d:tokens", "skipped the example")
    c = L.load_state(t, "t")["concepts"]["d:tokens"]
    assert not c.get("attempts") and not c.get("streak") and not c.get("due") and not c.get("taught")


def test_bad_input_and_damage_are_refused(t, home):
    with pytest.raises(UsageError):
        G.gap(t, "t", "d:tokens", "   ")
    with pytest.raises(UsageError):
        G.gap(t, "t", "d:tokens", "x", kind="vibes")
    with pytest.raises(UsageError):
        G.gap(t, "nope", "d:tokens", "x")
    (home / "tutor_gaps.jsonl").write_text(json.dumps({"date": "2030-03-19", "topic": "t", "concept": "d:tokens",
                                                       "kind": "vibes", "gap": "x"}) + "\n")
    with pytest.raises(NotEvaluable):
        G.gap(t, "t", "d:tokens", "y")                    # nothing appended past damage
    assert G.doctor(t) and G.doctor(t)[0][0] == "NOT EVALUABLE"


def test_gaps_on_untaught_concepts_are_counted_apart_and_the_record_says_so(t, home, capsys):
    code, out = run(home, "gap", "t", "d:tokens", "skipped the example", capsys=capsys)
    assert "is not marked taught" in out.out
    d = G.show_data(t, "t")
    assert (d["total"], d["taught"], d["untaught"]) == (1, 0, 1)


def test_a_damaged_line_is_named_when_reading_gaps(t, home, capsys):
    G.gap(t, "t", "d:tokens", "skipped the example")
    with (home / "tutor_gaps.jsonl").open("a") as fh:
        fh.write("{not json\n")
    code, out = run(home, "gaps", "t", "--json", capsys=capsys)
    d = json.loads(out.out)
    assert code == d["code"] == 2 and d["damaged_rows"] == 1 and d["total"] == 1


# --- the tutor's review at the close: misses seen afterwards, and what the learner noticed

def test_the_review_prints_the_questions_todays_gaps_and_what_to_ask(t, home, capsys):
    code, out = run(home, "gaps", "t", "--review", capsys=capsys)
    assert code == 0 and "logged today: 0 (none is a finding only after step 1)" in out.out
    assert "I found nothing in my own teaching today. Did you notice any sharp edges" in out.out
    for kind in ("unverified", "misread", "step", "process"):
        assert f"       {kind}" in out.out
    run(home, "gap", "t", "d:softmax", "taught the budget rule from memory", "--kind", "unverified")
    run(home, "gap", "t", "-", "asked a placement question before they chose", "--kind", "process")
    run(home, "gap", "t", "-", "the tables were too wide on my phone", "--kind", "process", "--by", "learner")
    code, out = run(home, "gaps", "t", "--review", capsys=capsys)
    assert "logged today: 3" in out.out
    assert "d:softmax  unverified: taught the budget rule from memory" in out.out
    assert "the session  process: the tables were too wide on my phone (the learner's words)" in out.out
    assert "I found 2 thing(s) in my own teaching today" in out.out        # the learner's own is not the tutor's
    assert "--by learner" in out.out and '"No" is not recorded' in out.out


def test_the_review_counts_only_today_and_this_topic(t, home, capsys):
    L.plan(t, "u")
    (home / "tutor_gaps.jsonl").write_text(json.dumps({"date": "2001-01-01", "topic": "t", "concept": "d:tokens",
                                                       "kind": "step", "gap": "an old one"}) + "\n")
    G.gap(t, "u", "-", "another topic's", kind="process")
    code, out = run(home, "gaps", "t", "--review", capsys=capsys)
    assert "logged today: 0" in out.out and "an old one" not in out.out and "another topic" not in out.out


def test_the_review_needs_a_topic_and_names_damage(t, home, capsys):
    code, out = run(home, "gaps", "--review", capsys=capsys)
    assert code != 0 and "give its topic" in out.err
    (home / "tutor_gaps.jsonl").write_text("{not json\n")
    code, out = run(home, "gaps", "t", "--review", capsys=capsys)
    assert code == 2 and "logged today: NOT EVALUABLE, 1 damaged line(s)" in out.out and "logged today: 0" not in out.out


def test_a_session_gap_and_a_learner_gap_are_read_back_apart(t, home, capsys):
    L.taught(t, "t", "d:softmax", "shares")
    G.gap(t, "t", "d:softmax", "skipped a step")
    G.gap(t, "t", "-", "too many questions at once", kind="process", by="learner")
    r = json.loads((home / "tutor_gaps.jsonl").read_text().splitlines()[-1])
    assert (r["concept"], r["by"]) == ("-", "learner")
    assert "by" not in json.loads((home / "tutor_gaps.jsonl").read_text().splitlines()[0])
    d = G.show_data(t, "t")
    whole = next(c for c in d["concepts"] if c["concept"] == "-")
    assert whole["gaps"] == [{"date": whole["gaps"][0]["date"], "kind": "process", "gap": "too many questions at once",
                              "by": "learner"}]
    assert (d["total"], d["about_session"], d["by_learner"]) == (2, 1, 1)
    with pytest.raises(UsageError):
        G.gap(t, "t", "-", "x", by="someone")


def test_session_opens_with_the_last_gaps_and_close_points_at_the_review(t, home, capsys):
    assert session(home, capsys, "t")[1]["tutor_gaps"] == {"damaged_rows": 0, "total": 0, "last": []}
    for i in range(4):
        G.gap(t, "t", "-", f"miss {i}", kind="process")
    tg = session(home, capsys, "t")[1]["tutor_gaps"]
    assert tg["total"] == 4 and [g["gap"] for g in tg["last"]] == ["miss 1", "miss 2", "miss 3"]
    assert tg["last"][-1]["kind"] == "process"
    code, out = run(home, "close", "t", "--three", "one thing", capsys=capsys)
    assert "then the tutor's review: `ken gaps t --review`" in out.out
    with (home / "tutor_gaps.jsonl").open("a") as fh:
        fh.write("{not json\n")
    code, d = session(home, capsys, "t")
    assert code == 2 and d["tutor_gaps"]["damaged_rows"] == 1           # the text then lists none of them


# --- a tutor gap follows a rename and a move ---------------------------------------------------------

def test_a_tutor_gap_follows_a_rename_and_a_move(cfg, home, monkeypatch, capsys):
    """Tutor_gaps.jsonl rows kept the id they were written under: after a rename the gap named a
    dead id, and after a move it stayed in the old topic."""
    from kenloop import gaps as GP
    make_topic(cfg, home, "net", ["a :: one :: x", "b :: two :: y"])
    make_topic(cfg, home, "sec", ["c :: three :: z"])
    GP.gap(cfg, "net", "a:one", "skipped the mask")
    GP.gap(cfg, "net", "b:two", "no example")
    (home / "topics" / "net" / "syllabus.md").write_text("## Concepts\n- a :: uno :: x\n- b :: two :: y\n")
    assert run(home, "rename", "net", "a:one", "a:uno")[0] == 0
    assert run(home, "move", "net", "b:two", "sec")[0] == 0
    got = {(r["topic"], r["concept"]) for r in GP.rows(cfg)}
    assert got == {("net", "a:uno"), ("sec", "b:two")}
    assert GP.latest(cfg, "sec")[1] == 1



def test_every_gaps_json_field_is_documented(t):
    import re
    section = doc_section("gaps [TOPIC] --json")
    named = set(re.findall(r"`(\w+)`", section))
    G.gap(t, "t", "d:tokens", "skipped the example")
    d = G.show_data(t)
    keys = set(d) | set(d["concepts"][0]) | set(d["concepts"][0]["gaps"][0]) | set(d["kinds"][0])
    assert keys <= named, f"undocumented: {sorted(keys - named)}"


def test_json_is_refused_with_review(t, home, capsys):
    code, out = run(home, "gaps", "t", "--review", "--json", capsys=capsys)
    assert code == 64 and "--json" in out.err
