"""Regressions from an adversarial real-world run: five agents played a strong,
an average and a weak learner, a newcomer installing from the README, and an adversary trying to make
the record show knowledge it never earned."""
import json
import os
import stat

import pytest

from kenloop import loop
from kenloop.career import graduate as G
from kenloop.core import height as HT
from kenloop.core import learn as L

from conftest import run


def topic(cfg, home, slug, lines, level="", outlets=()):
    L.plan(cfg, slug, outlets=outlets) if outlets else L.plan(cfg, slug)
    (home / "topics" / slug / "syllabus.md").write_text("## Concepts\n" + "".join(f"- {x}\n" for x in lines))
    L.sync(cfg, slug, quiet=True)
    if level:
        run(home, "settings", slug, "--level", level)


def at(monkeypatch, day):
    monkeypatch.setenv("KENLOOP_TODAY", day)


# ---- A. dates: a row from the future is damage, never fresh evidence ---------------------------

def test_a_row_dated_after_today_earns_nothing_and_doctor_says_so(cfg, home, monkeypatch, capsys):
    """Six ok answers recorded while the clock ran ahead read mastered/fresh, doctor CLEAN."""
    topic(cfg, home, "t", ["d :: c :: x"])
    for d in ("2030-07-01", "2030-07-05", "2030-07-20"):
        at(monkeypatch, d)
        L.record(cfg, "t", "d:c", "ok", quiet=True)
    at(monkeypatch, "2030-03-20")                         # the clock put right
    assert run(home, "rebuild", "t", "--skip-damaged")[0] == 0
    assert L.load_state(cfg, "t")["concepts"]["d:c"].get("streak", 0) == 0
    code, out = run(home, "doctor", capsys=capsys)
    assert code == 2 and "after today" in out.out and "CLEAN" not in out.out
    code, out = run(home, "validate", capsys=capsys)
    assert code == 2


def test_recall_with_a_last_review_after_today_is_unmeasured_not_fresh(cfg, home, monkeypatch):
    """With the clock before the last review, every concept read fresh 100%."""
    topic(cfg, home, "t", ["d :: c :: x"])
    L.record(cfg, "t", "d:c", "ok", quiet=True)
    at(monkeypatch, "2030-03-01")
    assert HT.recall_now(cfg, "t", "d:c") == (None, "")


def test_a_bad_clock_setting_is_a_usage_error_for_doctor_too(home, monkeypatch):
    """Doctor printed CLEAN, exit 0, with KENLOOP_TODAY=garbage."""
    at(monkeypatch, "garbage")
    assert run(home, "doctor")[0] == 64


def test_a_home_that_is_a_file_is_a_usage_error_not_an_internal_error(tmp_path, capsys):
    """NotADirectoryError surfaced as 'internal error'."""
    f = tmp_path / "home"
    f.write_text("x")
    code, out = run(f, "board", capsys=capsys)
    assert code == 64 and "is a file" in out.err and "internal error" not in out.err


def test_a_link_row_from_the_future_is_damage(cfg, home, monkeypatch):
    """A link dated 2099 was accepted."""
    topic(cfg, home, "a", ["x :: one :: y"], level="advanced")
    topic(cfg, home, "b", ["x :: two :: y"], level="beginner")
    with open(home / "links.jsonl", "a") as f:
        f.write(json.dumps({"date": "2099-01-01", "op": "link", "a": "a/x:one", "b": "b/x:two", "rel": "contains",
                            "by": "learner", "why": "w"}) + "\n")
    assert run(home, "links")[0] == 2


# ---- B. the lens: a miss is never fresh, a damaged topic lends nothing -------------------------

def test_lens_reads_a_concept_just_missed_as_missed_not_fresh(cfg, home, monkeypatch, capsys):
    """Right after a miss the lens read '[held here, fresh] 100%' (FSRS puts recall at 1 on the
    day of any review, a miss included)."""
    topic(cfg, home, "net", ["a :: subnetting :: cidr"])
    for d in ("2030-01-05", "2030-01-08", "2030-01-20", "2030-03-10"):
        at(monkeypatch, d)
        L.record(cfg, "net", "a:subnetting", "ok", quiet=True)
    at(monkeypatch, "2031-01-10")
    L.record(cfg, "net", "a:subnetting", "miss", quiet=True)
    _, out = run(home, "lens", "net", capsys=capsys)
    line = next(x for x in out.out.splitlines() if "subnetting" in x)
    assert "fresh" not in line and "missed" in line and "re-teach it first" in line


def test_lens_lends_nothing_from_a_topic_whose_record_is_damaged(cfg, home, monkeypatch, capsys):
    """Lens lent '[covered, fresh]' from a topic doctor and validate flagged."""
    topic(cfg, home, "hi", ["a :: whole :: x"], level="advanced")
    topic(cfg, home, "lo", ["a :: slice :: x"], level="beginner")
    at(monkeypatch, "2030-03-01")
    run(home, "link", "hi/a:whole", "lo/a:slice", "--why", "w")
    L.record(cfg, "hi", "a:whole", "ok", quiet=True)
    at(monkeypatch, "2030-03-20")
    with open(home / "topics" / "hi" / "log.jsonl", "a") as f:
        f.write("{not json\n")
    code, out = run(home, "lens", "lo", capsys=capsys)
    assert code == 2 and "[covered" not in out.out and "NOT EVALUABLE: hi:" in out.out


# ---- C. the checks agree ------------------------------------------------------------------------

def test_validate_fails_a_damaged_links_ledger_like_links_and_doctor_do(cfg, home, capsys):
    """Validate exited 0 on links.jsonl with an unknown rel."""
    topic(cfg, home, "a", ["x :: one :: y"])
    (home / "links.jsonl").write_text(json.dumps({"date": "2030-03-01", "op": "link", "a": "a/x:one",
                                                  "b": "a/x:one", "rel": "bogus"}) + "\n")
    code, out = run(home, "validate", capsys=capsys)
    assert code == 2 and "0 failure(s), 0 warning(s), 0 damaged" not in out.out


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="needs a non-root POSIX user")
def test_doctor_names_a_read_only_home(cfg, home, capsys):
    """Doctor CLEAN on a home where record failed with PermissionError."""
    topic(cfg, home, "t", ["d :: c :: x"])
    mode = home.stat().st_mode
    home.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        code, out = run(home, "doctor", capsys=capsys)
    finally:
        home.chmod(mode)
    assert code == 2 and "read-only" in out.out


def test_doctor_does_not_send_a_study_only_home_to_the_job_search(cfg, home, capsys):
    """'no upskill.json yet: run ken jobs upskill' on every run."""
    topic(cfg, home, "t", ["d :: c :: x"])
    code, out = run(home, "doctor", capsys=capsys)
    assert "upskill" not in out.err + out.out and "role(s)" not in out.out and "checked 1 topic(s)" in out.out


# ---- D. forgetting reaches next, board, mastery and graduation ---------------------------------

def _passed_months_ago(cfg, home, monkeypatch):
    topic(cfg, home, "net", ["a :: one :: x", "a :: two :: y"], outlets=("career",))
    at(monkeypatch, "2030-01-01")
    run(home, "cert", "exam-date", "net", "--set", "2030-03-01")
    for d in ("2030-01-02", "2030-01-05", "2030-01-15"):
        at(monkeypatch, d)
        for c in ("a:one", "a:two"):
            L.record(cfg, "net", c, "ok", quiet=True)
    at(monkeypatch, "2030-03-01")
    run(home, "cert", "passed", "net")
    at(monkeypatch, "2032-06-01")                         # default FSRS: three oks fade below 70% in ~2 years


def test_next_offers_a_recheck_when_a_passed_topic_has_faded(cfg, home, monkeypatch):
    """Months after a pass, next said nothing was ripe while lens read every line faded."""
    _passed_months_ago(cfg, home, monkeypatch)
    assert HT.faded(cfg, "net")
    e = next(x for x in loop.evaluate(cfg) if x["rule"] == "recheck")
    assert e["status"] == "fired" and e["argv"][1:] == ["due", "net"] and "faded since you passed" in e["reason"]


def test_board_and_mastery_show_faded_recall(cfg, home, monkeypatch, capsys):
    """Board and mastery said mastered with no age."""
    _passed_months_ago(cfg, home, monkeypatch)
    _, out = run(home, "board", capsys=capsys)
    assert "faded 2 (re-check)" in out.out and "[passed 2030-03-01: off the schedule]" in out.out
    _, out = run(home, "mastery", "net", capsys=capsys)
    assert "(faded): re-check it" in out.out and "recall now" in out.out


def test_a_faded_concept_is_held_back_from_graduation(cfg, home, monkeypatch):
    """Next pushed 13 concepts into facts.md whose recall read faded."""
    _passed_months_ago(cfg, home, monkeypatch)
    ev = {"passed": ["a:one", "a:two"], "suspect": [], "not retained": [], "not breadth-tested": [],
          "drilled solo": []}
    monkeypatch.setattr(G.L, "graduation_evidence", lambda *a, **k: ev)
    g = G.graduation(cfg, "net")
    assert g["candidates"] == [] and sorted(g["faded"]) == ["a:one", "a:two"]


# ---- E. credit the record cannot back is labelled ------------------------------------------------

def test_mastery_labels_credit_with_no_banked_question(cfg, home, monkeypatch, capsys):
    """Three self-graded oks on a never-taught concept read mastered with no label."""
    topic(cfg, home, "g", ["chords :: open chords :: G C D"])
    for d in ("2030-03-06", "2030-03-08", "2030-03-20"):
        at(monkeypatch, d)
        L.record(cfg, "g", "chords:open-chords", "ok", quiet=True)
    _, out = run(home, "mastery", "g", capsys=capsys)
    assert "no banked question" in out.out


def test_a_claimed_pass_is_shown_beside_what_the_record_holds(cfg, home, monkeypatch, capsys):
    """A pass on a topic at 0/N mastered printed a credential and nothing else."""
    topic(cfg, home, "py", ["b :: loops :: for", "b :: funcs :: def"], outlets=("career",))
    at(monkeypatch, "2030-03-01")
    run(home, "cert", "exam-date", "py", "--set", "2030-04-01")
    at(monkeypatch, "2030-03-20")
    _, out = run(home, "cert", "passed", "py", "--on", "2030-03-19", capsys=capsys)
    assert "your record here does not show it yet: 0/2 mastered" in out.out


# ---- F. next is a clear single action ---------------------------------------------------------

def test_next_after_a_first_question_points_at_it_not_at_nothing(home, capsys):
    """After `ken ask` on a fresh home, next said NOT EVALUABLE 'nothing to work on yet'."""
    run(home, "ask", "how do I know if my A/B test result is real?")
    code, out = run(home, "next", capsys=capsys)
    assert "nothing to work on yet" not in out.out and "no ladder yet" in out.out


def test_next_says_to_teach_again_a_due_concept_missed_last_time(cfg, home, monkeypatch, capsys):
    """Next said `due` (ask it cold) while due said RE-TEACH FIRST."""
    topic(cfg, home, "s", ["b :: p value :: x"])
    at(monkeypatch, "2030-03-05")
    L.record(cfg, "s", "b:p-value", "miss", quiet=True)
    at(monkeypatch, "2030-03-20")
    e = next(x for x in loop.evaluate(cfg) if x["rule"] == "reviews")
    assert e["status"] == "fired" and "teach those again" in e["reason"]


# ---- residuals (the small ones) -----------------------------------------------------

def test_doctor_flags_history_whose_syllabus_line_is_gone(cfg, home, monkeypatch, capsys):
    """A hand-renamed syllabus line orphaned a concept's history; doctor said CLEAN."""
    topic(cfg, home, "t", ["d :: c :: x"])
    L.record(cfg, "t", "d:c", "ok", quiet=True)
    (home / "topics" / "t" / "syllabus.md").write_text("## Concepts\n- d :: c renamed :: x\n")
    L.sync(cfg, "t", quiet=True)
    code, out = run(home, "doctor", capsys=capsys)
    assert code >= 1 and "FINDING t/d:c: has a history" in out.out and "CLEAN" not in out.out


def test_rebuild_names_what_a_hand_edited_log_changed(cfg, home, monkeypatch, capsys):
    """Misses deleted from log.jsonl, then rebuild accepted it without a word."""
    topic(cfg, home, "t", ["d :: c :: x"])
    for d in ("2030-03-02", "2030-03-04"):
        at(monkeypatch, d)
        L.record(cfg, "t", "d:c", "miss", quiet=True)
    log = home / "topics" / "t" / "log.jsonl"
    log.write_text(log.read_text().splitlines()[0] + "\n")
    _, out = run(home, "rebuild", "t", capsys=capsys)
    assert "changed d:c" in out.out and "2 -> 1 answer(s)" in out.out and "lost rows" in out.out


def test_a_new_topic_close_to_an_existing_one_is_named(cfg, home, capsys):
    """`ken plan` with a typo'd slug silently made a second topic."""
    L.plan(cfg, "python-basics")
    _, out = run(home, "plan", "pyton-basics", capsys=capsys)
    assert "close to the existing python-basics" in out.err


def test_a_loose_concept_name_says_what_it_was_read_as(cfg, home, capsys):
    """'chord' recorded a graded answer for chords:open-chords with no echo of the match."""
    topic(cfg, home, "g", ["chords :: open chords :: G"])
    _, out = run(home, "record", "g", "open", "ok", capsys=capsys)
    assert "'open' read as chords:open-chords" in out.err


def test_the_no_bank_warning_is_said_once_per_concept(cfg, home, monkeypatch, capsys):
    """The 'bank it' warning on every record."""
    topic(cfg, home, "t", ["d :: c :: x"])
    at(monkeypatch, "2030-03-02")
    _, first = run(home, "record", "t", "d:c", "ok", capsys=capsys)
    at(monkeypatch, "2030-03-06")
    _, second = run(home, "record", "t", "d:c", "ok", capsys=capsys)
    assert "no banked question" in first.err and "no banked question" not in second.err


def test_overdue_reviews_say_how_late(cfg, home, monkeypatch, capsys):
    """Overdue items showed only a past date."""
    topic(cfg, home, "t", ["d :: c :: x"])
    at(monkeypatch, "2030-03-02")
    L.record(cfg, "t", "d:c", "miss", quiet=True)
    at(monkeypatch, "2030-05-02")
    _, out = run(home, "due", "t", capsys=capsys)
    assert "month(s) late)" in out.out or "week(s) late)" in out.out


def test_calibration_names_no_verdict_from_three_answers(cfg, home, monkeypatch, capsys):
    """OVERCONFIDENT from three answers, while misconceptions says too few."""
    topic(cfg, home, "t", ["d :: c :: x"])
    for d in ("2030-03-02", "2030-03-04", "2030-03-06"):
        at(monkeypatch, d)
        L.record(cfg, "t", "d:c", "miss", confidence="high", quiet=True)
    _, out = run(home, "calibration", "t", capsys=capsys)
    assert "OVERCONFIDENT" not in out.out and "too few for a verdict" in out.out


def test_an_area_list_written_with_commas_gets_the_right_form(cfg, home, capsys):
    """'--area a=90,b=85' said 'no such domain a=90'."""
    topic(cfg, home, "c", ["a :: x :: y", "b :: z :: y"], outlets=("career",))
    code, out = run(home, "cert", "assessment", "c", "--source", "s", "--area", "a=90,b=85", capsys=capsys)
    assert code == 64 and "one --area per vendor area" in out.err and "no such domain" not in out.err


def test_closing_a_session_where_nothing_happened_is_refused(cfg, home, capsys):
    """Close on a topic with no activity recorded a phantom session."""
    topic(cfg, home, "t", ["d :: c :: x"])
    code, out = run(home, "close", "t", capsys=capsys)
    assert code == 64 and "nothing happened in t today" in out.err


def test_an_empty_job_search_is_not_evaluable(home, capsys):
    """Jobs board / rank printed empty tables, exit 0."""
    for verb in ("board", "rank"):
        code, out = run(home, "jobs", verb, capsys=capsys)
        assert code == 2 and "no roles tracked" in out.out


def test_next_says_welcome_back_after_a_long_gap(cfg, home, monkeypatch, capsys):
    """Six months away and next said nothing about it."""
    topic(cfg, home, "t", ["d :: c :: x"])
    at(monkeypatch, "2030-03-02")
    L.record(cfg, "t", "d:c", "ok", quiet=True)
    at(monkeypatch, "2030-04-01")
    _, out = run(home, "next", capsys=capsys)
    assert "welcome back" not in out.out
    at(monkeypatch, "2030-09-02")
    _, out = run(home, "next", capsys=capsys)
    assert "welcome back: your last answer was 2030-03-02, 6 month(s) ago" in out.out
