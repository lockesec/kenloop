"""The session journal, a module built only through the seams; never evidence."""
import json

import pytest

from kenloop import journal as J
from kenloop.core import learn as L
from kenloop.core.errors import NotEvaluable, UsageError

from conftest import at, make_topic, run


@pytest.fixture
def t(cfg, home):
    L.plan(cfg, "t")
    (home / "topics" / "t" / "syllabus.md").write_text("# T\n\n## Concepts\n- d :: Tokens :: text to ids\n")
    L.sync(cfg, "t", quiet=True)
    return cfg


def test_close_records_the_session_and_the_fuzzy_one_opens_the_next(t, home, capsys):
    assert run(home, "close", "t", "--three", "ids", "--three", "vocab", "--fuzzy", "byte-pair merges",
               "--perceived", "4", "--idea", "d:tokens", "--minutes", "30", "--chunks", "6", "--acts", "5",
               "--why", "3", "--what", "1")[0] == 0
    r = J.rows(t)[0]
    assert (r["topic"], r["ideas"], r["three"], r["perceived"], r["acts"], r["chunks"]) == \
        ("t", ["d:tokens"], ["ids", "vocab"], 4, 5, 6)
    assert "fuzzy: byte-pair merges" in (home / "topics" / "t" / "tutor.md").read_text()
    capsys.readouterr()
    run(home, "sessions")
    assert "learner acts: 5/6 chunks (83%) over 1 of 1 session(s) counted" in capsys.readouterr().out


def test_absent_counts_read_as_not_counted_never_zero(t, home, capsys):
    run(home, "close", "t", "--three", "ids")
    capsys.readouterr()
    run(home, "sessions")
    out = capsys.readouterr().out
    assert "acts not counted" in out and "learner acts: not counted in any of 1 session(s)" in out


def test_bad_input_is_refused(t, home):
    with pytest.raises(UsageError):
        J.close(t, "t", three=["a", "b", "c", "d"])
    with pytest.raises(ValueError):
        J._check({"date": "2030-03-20", "topic": "t", "chunks": 2, "acts": 3})
    (home / "sessions.jsonl").write_text(json.dumps({"date": "2030-03-19", "topic": "t", "perceived": 9}) + "\n")
    with pytest.raises(NotEvaluable):
        J.close(t, "t", three=["a"])                      # nothing appended past damage


def test_the_journal_is_never_evidence(t):
    J.close(t, "t", three=["ids"], ideas=["d:tokens"], perceived=5)
    c = L.load_state(t, "t")["concepts"]["d:tokens"]
    assert not c.get("attempts") and not c.get("streak") and not c.get("due")


def test_perceived_takes_the_learners_own_words(t, home, capsys):
    run(home, "close", "t", "--three", "ids", "--perceived", "a little better, some stuck, still weak")
    r = J.rows(t)[0]
    assert r["perceived"] is None and r["felt"] == "a little better, some stuck, still weak"
    capsys.readouterr()
    run(home, "sessions")
    assert "felt: 'a little better, some stuck, still weak'" in capsys.readouterr().out


def test_a_number_out_of_range_is_refused_and_words_are_not_a_number(t):
    with pytest.raises(UsageError):
        J.close(t, "t", three=["a"], perceived="9")
    J.close(t, "t", three=["a"], perceived=" 3 ")
    assert (J.rows(t)[0]["perceived"], "felt" in J.rows(t)[0]) == (3, False)


@pytest.mark.parametrize("v", ["-1", "3.5", "0", "6", "10", "  "])
def test_a_number_shaped_or_blank_value_must_be_a_whole_1_to_5(t, v):
    with pytest.raises(UsageError):
        J.close(t, "t", three=["a"], perceived=v)


@pytest.mark.parametrize("v", ["²", "①"])
def test_digit_like_symbols_are_words_not_a_crash(t, v):
    J.close(t, "t", three=["a"], perceived=v)
    assert J.rows(t)[0]["felt"] == v



# ---- the close's flags are usage errors, never an internal error ----

@pytest.fixture
def t_topic(cfg):
    L.plan(cfg, "t")
    return cfg


def test_more_acts_than_chunks_is_a_usage_error_naming_both_flags(t_topic):
    with pytest.raises(UsageError, match="--acts 4 is more than --chunks 2"):
        J.close(t_topic, "t", chunks=2, acts=4)
    with pytest.raises(UsageError, match="negative"):
        J.close(t_topic, "t", minutes=-5)
    assert J.rows(t_topic) == []


@pytest.mark.parametrize("three", ["a | b | c", "a|b", "first; second; third"])
def test_one_three_holding_separators_is_refused(t_topic, three):
    with pytest.raises(UsageError, match="the flag repeats"):
        J.close(t_topic, "t", three=[three])


def test_ordinary_text_and_repeated_flags_still_close(t_topic):
    assert J.close(t_topic, "t", three=["tokens become vectors", "b"], chunks=3, acts=3) == 0
    assert J.close(t_topic, "t", three=["ratio a:b, then b-c"]) == 0
    assert [len(r["three"]) for r in J.rows(t_topic)] == [2, 1]


# ---- the grader is kept on a recall row, and never decides it ----

def test_a_recall_row_keeps_its_grader_and_the_given_verdict(t_topic, home):
    (home / "topics" / "t" / "syllabus.md").write_text("# T\n\n## Concepts\n- d :: X :: y\n")
    L.sync(t_topic, "t", quiet=True)
    row = L.record(t_topic, "t", "d:x", "partial", grader="claude-opus-5-5", quiet=True)
    assert row["grader"] == "claude-opus-5-5" and row["result"] == "partial"
    assert "grader" not in L.record(t_topic, "t", "d:x", "ok", quiet=True)
    with pytest.raises(UsageError, match="--rubric, the belief options and --open"):
        L.record(t_topic, "t", "d:x", "ok", rubric={"chain": 2}, quiet=True)
    assert run(home, "rebuild", "t", "--check")[0] == 0     # replay accepts the stored grader


# ---- a close count passed as text says what it counts ----

def test_a_count_flag_given_the_questions_says_it_takes_a_number(t, home, capsys):
    code, out = run(home, "close", "t", "--three", "a", "--why", "why does attention scale?", capsys=capsys)
    assert code != 0 and "takes a count (how many why/what-if questions you asked), not text" in out.err
    assert J.rows(t) == []
    assert run(home, "close", "t", "--three", "a", "--why", "2")[0] == 0
    assert J.rows(t)[-1]["why"] == 2


def test_the_help_says_each_count_is_how_many(home, capsys):
    import contextlib
    with contextlib.suppress(SystemExit):
        run(home, "close", "--help")
    out = capsys.readouterr().out
    assert "--why N" in out and "how many why/what-if questions" in out


# --- a close where nothing happened ------------------------------------------------------------------

def test_closing_a_session_where_nothing_happened_is_refused(cfg, home, capsys):
    """Close on a topic with no activity recorded a phantom session."""
    make_topic(cfg, home, "t", ["d :: c :: x"])
    code, out = run(home, "close", "t", capsys=capsys)
    assert code == 64 and "nothing happened in t today" in out.err


# --- a damaged journal line is named; a second empty close is refused --------------------------------

def test_sessions_names_a_damaged_journal_line(cfg, home, monkeypatch, capsys):
    """`ken sessions` read past a damaged sessions.jsonl line; its totals then left it out unsaid."""
    make_topic(cfg, home, "j", ["a :: Alpha :: x"])
    assert run(home, "close", "j", "--three", "one", "--minutes", "20")[0] == 0
    with (home / "sessions.jsonl").open("a") as f:
        f.write("{not json\n")
    code, out = run(home, "sessions", capsys=capsys)
    assert code == 2 and "NOT EVALUABLE row: sessions.jsonl" in out.out


def test_a_second_empty_close_the_same_day_is_refused(cfg, home, monkeypatch):
    """Closing twice with nothing to say wrote two empty journal rows for one sitting."""
    from kenloop import journal as J
    make_topic(cfg, home, "net", ["a :: subnetting :: cidr"])
    at(monkeypatch, "2030-01-01")
    L.record(cfg, "net", "a:subnetting", "ok", quiet=True)
    assert run(home, "close", "net")[0] == 0
    n = len(J.rows(cfg, "net"))
    assert run(home, "close", "net")[0] == 64
    assert len(J.rows(cfg, "net")) == n
    assert run(home, "close", "net", "--three", "one", "--three", "two", "--three", "three")[0] == 0   # content still goes in
    assert len(J.rows(cfg, "net")) == n + 1



def test_a_close_refused_for_its_fuzzy_line_writes_no_row(cfg, home):
    """--fuzzy with a line break wrote the row, said 'session closed', then exited 64; a retry doubled it."""
    from kenloop import journal as J
    from kenloop.core.errors import UsageError
    make_topic(cfg, home, "net", ["a :: subnetting :: cidr"])
    L.record(cfg, "net", "a:subnetting", "ok", quiet=True)
    with pytest.raises(UsageError):
        J.close(cfg, "net", fuzzy="a\nb")
    assert J.rows(cfg, "net") == []
