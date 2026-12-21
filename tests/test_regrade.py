"""Found in use (2026-12-01): the tutor graded a cold recall partial, with a piece, for
not listing every item, when the question asked only for the rule. The learner caught it. Nothing
could correct the grade: the wrong partial stayed in the record and marked the concept re-teach
first, and only a tutor gap said otherwise.

`ken regrade` corrects it. The answer's log row is never rewritten; the correction is its own row in
regrades.jsonl, and every reader of the log sees the answer as regraded, so state replays as if the
answer had been graded right the first time.
"""
import json

import pytest

from kenloop.core import integrity as I
from kenloop.core import learn as L
from kenloop.core.errors import UsageError

from conftest import at, make_topic, rows, run


@pytest.fixture
def t(cfg, home):
    for slug in ("t", "u"):
        L.plan(cfg, slug)
        (home / "topics" / slug / "syllabus.md").write_text("## Concepts\n- d :: c0 :: x\n- d :: c1 :: y\n")
        L.sync(cfg, slug, quiet=True)
    return home


def con(cfg, slug="t", cid="d:c0"):
    return L.load_state(cfg, slug)["concepts"][cid]


def test_a_partial_regraded_ok_reads_as_if_it_had_been_ok_and_the_row_stays(cfg, t, capsys):
    L.record(cfg, "t", "d:c0", "partial", piece="40 is a Quantity entity", quiet=True)
    assert con(cfg)["reteach_piece"] == "40 is a Quantity entity"
    before = rows(t, "t")
    L.regrade(cfg, "t", "d:c0", "ok", why="the question asked for the rule, not a full list", by="learner")
    out = capsys.readouterr().out
    assert "now ok (was partial)" in out and "learner's correction" in out and "stays as written" in out
    assert rows(t, "t") == before                                         # the log row is not rewritten
    L.record(cfg, "u", "d:c0", "ok", quiet=True)                         # graded right the first time
    assert L.mastery_view(con(cfg)) == L.mastery_view(con(cfg, "u"))
    assert "reteach" not in con(cfg)
    fix = json.loads((t / "topics" / "t" / "regrades.jsonl").read_text())
    assert fix["was"] == "partial" and fix["result"] == "ok" and fix["by"] == "learner" and fix["n"] == 1
    assert L.audit(cfg, "t") == ([], [])


def test_no_drift_after_a_regrade(cfg, t):
    L.record(cfg, "t", "d:c0", "miss", quiet=True)
    L.regrade(cfg, "t", "d:c0", "ok", why="misread")
    assert L.audit(cfg, "t") == ([], [])


def test_regrading_down_to_a_partial_with_a_piece_marks_re_teach_first(cfg, t):
    L.record(cfg, "t", "d:c0", "ok", quiet=True)
    L.regrade(cfg, "t", "d:c0", "partial", why="missed a part on re-read", piece="the Quantity type")
    c = con(cfg)
    assert c["reteach_piece"] == "the Quantity type" and c["streak"] == 0


def test_the_nth_answer_of_a_day_is_the_one_corrected(cfg, t):
    L.record(cfg, "t", "d:c0", "miss", quiet=True)
    L.record(cfg, "t", "d:c0", "ok", quiet=True)                         # a repeat the same day
    L.regrade(cfg, "t", "d:c0", "ok", why="the first was misread", n=1)
    got = [r["result"] for r in L.read_log(cfg, "t")[0]]
    assert got == ["ok", "ok"]
    assert [r["result"] for r in L.read_log(cfg, "t", raw=True)[0]] == ["miss", "ok"]
    with pytest.raises(UsageError, match="--n 1 to 2"):
        L.regrade(cfg, "t", "d:c0", "partial", why="x", n=3)


@pytest.mark.parametrize("setup,match", [
    (lambda cfg: L.taught(cfg, "t", "d:c0", quiet=True), "no graded answer"),
    (lambda cfg: L.record(cfg, "t", "d:c0", "ok", mode="predict", quiet=True), "no graded answer"),
])
def test_rows_that_carry_no_hand_grade_are_refused(cfg, t, setup, match):
    setup(cfg)
    with pytest.raises(UsageError, match=match):
        L.regrade(cfg, "t", "d:c0", "ok", why="x")


def test_a_regrade_needs_a_reason_a_change_and_a_real_date(cfg, t):
    L.record(cfg, "t", "d:c0", "partial", quiet=True)
    with pytest.raises(UsageError, match="says why"):
        L.regrade(cfg, "t", "d:c0", "ok", why="  ")
    with pytest.raises(UsageError, match="already partial"):
        L.regrade(cfg, "t", "d:c0", "partial", why="x")
    with pytest.raises(UsageError, match="no graded answer on 2030-01-01"):
        L.regrade(cfg, "t", "d:c0", "ok", why="x", on="2030-01-01")
    with pytest.raises(UsageError, match="--piece"):
        L.regrade(cfg, "t", "d:c0", "ok", why="x", piece="y")
    assert not (t / "topics" / "t" / "regrades.jsonl").exists()


def test_a_regrade_follows_a_renamed_concept(cfg, t):
    L.record(cfg, "t", "d:c0", "partial", piece="p", quiet=True)
    L.regrade(cfg, "t", "d:c0", "ok", why="x")
    syl = t / "topics" / "t" / "syllabus.md"
    syl.write_text(syl.read_text().replace("d :: c0 ::", "d :: zero ::"))
    I.rename(cfg, "t", "d:c0", "d:zero")
    assert "reteach" not in con(cfg, cid="d:zero")
    assert L.audit(cfg, "t") == ([], [])


def test_a_regrade_that_matches_no_answer_is_a_problem_never_silent(cfg, t):
    L.record(cfg, "t", "d:c0", "partial", quiet=True)
    L.regrade(cfg, "t", "d:c0", "ok", why="x")
    p = t / "topics" / "t" / "regrades.jsonl"
    p.write_text(p.read_text().replace('"n": 1', '"n": 2'))              # hand-edited past the answers
    probs = L.read_log(cfg, "t")[1]
    assert probs and "matches no graded answer" in probs[0]


def test_the_cli_verb(t, capsys):
    run(t, "record", "t", "d:c0", "partial", "--piece", "p")
    code, out = run(t, "regrade", "t", "d:c0", "ok", "--why", "asked for the rule", "--by", "learner",
                    capsys=capsys)
    assert code == 0 and "now ok (was partial)" in out.out


# --- regrade dates, guesses and legacy rows ----------------------------------------------------------

def test_regrade_on_a_date_that_does_not_exist_is_a_usage_error_not_a_crash(cfg, home, monkeypatch, capsys):
    make_topic(cfg, home, "net", ["a :: one :: x"])
    at(monkeypatch, "2030-01-01")
    L.record(cfg, "net", "a:one", "ok", quiet=True)
    code, out = run(home, "regrade", "net", "a:one", "miss", "--why", "w", "--on", "2030-02-30", capsys=capsys)
    assert code == 64 and "internal error" not in out.err and "not a date" in out.err


def test_a_guess_stays_a_guess_after_two_regrades(cfg, home, monkeypatch):
    """Ok(guess) -> miss -> ok lost the guess, so the guessed answer read unaided."""
    make_topic(cfg, home, "net", ["a :: one :: x"])
    at(monkeypatch, "2030-01-01")
    L.record(cfg, "net", "a:one", "ok", guess=True, quiet=True)
    L.regrade(cfg, "net", "a:one", "miss", "w")
    L.regrade(cfg, "net", "a:one", "ok", "w")
    row = [r for r in L.read_log(cfg, "net")[0] if r.get("concept") == "a:one"][-1]
    assert row["result"] == "ok" and row["guess"] is True


def test_a_legacy_row_without_result_regrades_from_what_it_was(cfg, home, monkeypatch):
    import json
    import pytest
    from kenloop.core.errors import UsageError
    make_topic(cfg, home, "net", ["a :: one :: x"])
    log = home / "topics" / "net" / "log.jsonl"
    with open(log, "a") as f:
        f.write(json.dumps({"date": "2030-01-01", "concept": "a:one", "correct": False}) + "\n")
    run(home, "rebuild", "net")
    at(monkeypatch, "2030-01-02")
    with pytest.raises(UsageError, match="already miss"):
        L.regrade(cfg, "net", "a:one", "miss", "w", on="2030-01-01")
    fix = L.regrade(cfg, "net", "a:one", "ok", "w", on="2030-01-01")
    assert fix["was"] == "miss"

