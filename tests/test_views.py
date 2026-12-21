"""Read-only views: dive, foundations, mastery and board."""
import json
import re

import pytest

from kenloop import loop
from kenloop.core import height as HT
from kenloop.core import learn as L
from kenloop.core import views as V
from kenloop.core.errors import NOT_EVALUABLE
from kenloop.career import graduate as G

from conftest import at, doc_section, make_topic, run

SYLLABUS = """# Web

## Concepts
- http :: Request :: what a client sends :: cluster:message
- http :: Response :: what a server sends back :: cluster:message
- http :: Status codes :: three digits that say how it went
"""


@pytest.fixture
def web(cfg, home):
    L.plan(cfg, "web")
    (home / "topics" / "web" / "syllabus.md").write_text(SYLLABUS)
    L.sync(cfg, "web", quiet=True)
    L.bank(cfg, "web", "http:request", "What does a request always carry?", "a method and a target",
           "notes.md#request", why="the server needs to know what and where")
    return home / "topics" / "web"


def test_dive_menu_puts_a_confident_miss_first(cfg, web, capsys):
    L.record(cfg, "web", "http:status-codes", "miss", quiet=True)
    L.record(cfg, "web", "http:response", "miss", confidence="high", quiet=True)
    capsys.readouterr()
    assert V.dive(cfg, "web") == 0
    out = capsys.readouterr().out.splitlines()
    assert "http:response" in out[1] and "confident miss" in out[2]
    assert any("http:status-codes" in x for x in out) and any("never right unaided" in x for x in out)


def test_dive_with_nothing_flagged_says_so(cfg, web, capsys):
    V.dive(cfg, "web")
    assert "nothing flagged" in capsys.readouterr().out


def test_dive_on_a_concept_opens_the_answers_and_the_look_alikes(cfg, web, capsys):
    L.record(cfg, "web", "http:request", "miss", note="thinks a body is required", quiet=True)
    L.record(cfg, "web", "http:request", "miss", note="thinks a body is required", quiet=True)
    capsys.readouterr()
    assert V.dive(cfg, "web", "http:request") == 0
    out = capsys.readouterr().out
    assert "recurring misconception (x2): thinks a body is required" in out
    assert "A: a method and a target" in out and "ref: notes.md#request" in out
    assert "Look-alikes (cluster message)" in out and "http:response" in out
    assert "--mode learn" in out


def test_a_check_after_a_dive_earns_no_credit(cfg, home, web):
    assert run(home, "record", "web", "http:request", "ok", "--mode", "learn")[0] == 0
    c = L.load_state(cfg, "web")["concepts"]["http:request"]
    assert c["streak"] == 0 and not c.get("correct_days")


def test_foundations_scaffolds_once_and_then_shows_the_note(cfg, web, capsys):
    V.foundations(cfg, "web")
    assert "0/3 concept(s) have a note" in capsys.readouterr().out
    V.foundations(cfg, "web", "http:request")
    assert "--scaffold" in capsys.readouterr().out
    assert V.foundations(cfg, "web", "http:request", scaffold=True) == 0
    note = web / "foundations" / "http--request.md"
    assert note.exists() and "## Where it stops" in note.read_text()
    note.write_text(note.read_text().replace("(the primitives: what it is, from zero)", "bytes on a socket"))
    capsys.readouterr()
    V.foundations(cfg, "web", "http:request", scaffold=True)          # never overwrites
    assert "bytes on a socket" in capsys.readouterr().out
    V.foundations(cfg, "web")
    assert "1/3 concept(s) have a note" in capsys.readouterr().out


def test_mastery_shows_badges_calibration_and_reasoning(cfg, web, capsys, monkeypatch):
    monkeypatch.setenv("KENLOOP_GRADER", "test-model")
    L.record(cfg, "web", "http:request", "ok", confidence="high", qtype="recall", quiet=True)
    L.record(cfg, "web", "http:response", "partial", mode="dialogue",
             rubric={"chain": 2, "predict": 0, "limits": 2}, quiet=True)
    d = V.mastery_data(cfg, "web")
    assert d["exam_scope"] == 3 and d["counts"]["mastered"] == 0
    assert d["counts"]["fair"] == 1 and d["counts"]["new"] == 2
    assert d["calibration"] == {"high": {"right": 1, "stated": 1}}
    assert {k: (v["mean"], v["n"]) for k, v in d["reasoning"].items()} == {"chain": (2.0, 1), "predict": (0.0, 1),
                                                                    "limits": (2.0, 1)}
    assert d["weakest_move"] == "predict"
    assert d["by_type"] == {"recall": {"right": 1, "asked": 1}}
    assert d["blind_spot"] is None                            # one type: nothing to call a blind spot


def test_board_lists_every_topic_and_reports_a_damaged_one(cfg, home, web, capsys):
    L.plan(cfg, "history")
    d = V.board_data(cfg)
    assert d["code"] == 0 and d["damaged"] == []
    assert {r["topic"]: r["outlets"] for r in d["topics"]} == {"history": [], "web": []}
    (web / "concepts.json").write_text("{not json")
    d = V.board_data(cfg)
    assert d["code"] == NOT_EVALUABLE and [r["topic"] for r in d["topics"]] == ["history"]
    assert [x["topic"] for x in d["damaged"]] == ["web"]


def test_the_cli_runs_the_views(home, web, capsys):
    for argv in (["dive", "web"], ["foundations", "web"], ["mastery", "web"],
                 ["board"]):
        assert run(home, *argv)[0] == 0, argv


DEPTH_SYLLABUS = SYLLABUS + """- http :: TCP handshake :: what happens under a request :: scope:depth
- tls :: Certificates :: who vouches for a server
"""


def test_depth_scope_is_listed_apart_and_never_in_the_denominator(cfg, home, web, capsys):
    """An exam topic studied deep read 0/40 with 7 depth on-ramps in the count."""
    (home / "topics" / "web" / "syllabus.md").write_text(DEPTH_SYLLABUS)
    L.sync(cfg, "web", quiet=True)
    L.record(cfg, "web", "http:tcp-handshake", "miss", quiet=True)
    L.record(cfg, "web", "http:request", "ok", quiet=True)
    d = V.mastery_data(cfg, "web")
    assert (d["exam_scope"], d["depth_scope"], d["counts"]["mastered"]) == (4, 1, 0)
    assert d["counts"]["weak"] == 0               # the depth miss is not an exam weakness
    cov = d["coverage"]
    assert (cov["answered"], cov["total"]) == (1, 4)
    doms = {x["domain"]: x for x in cov["domains"]}
    assert doms["tls"]["unmeasured"] and (doms["http"]["answered"], doms["http"]["total"]) == (1, 3)
    row = next(c for c in d["concepts"] if c["concept"] == "http:tcp-handshake")
    assert row["scope"] == "depth" and row["badge"] == "weak"
    assert d["concepts"][-1] is row               # depth rows are listed apart, after the exam rows
    row = next(r for r in V.board_data(cfg)["topics"] if r["topic"] == "web")
    assert (row["mastered"], row["exam_scope"], row["pct"], row["depth_scope"]) == (0, 4, 0, 1)


def test_a_topic_with_no_depth_scope_reads_as_before(cfg, web):
    d = V.mastery_data(cfg, "web")
    assert (d["exam_scope"], d["depth_scope"], d["coverage"]) == (3, 0, None)
    assert {c["scope"] for c in d["concepts"]} == {"exam"}


# --- forgetting reaches next, board, mastery and graduation; credit the record cannot back is labelled -----

def _passed_months_ago(cfg, home, monkeypatch):
    make_topic(cfg, home, "net", ["a :: one :: x", "a :: two :: y"], outlets=("career",))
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
    code, out = run(home, "board", "--json", capsys=capsys)
    (row,) = json.loads(out.out)["topics"]
    assert code == 0 and (row["faded"], row["passed"]) == (2, "2030-03-01")
    code, out = run(home, "mastery", "net", "--json", capsys=capsys)
    assert code == 0
    assert {c["recall"]["band"] for c in json.loads(out.out)["concepts"]} == {"faded"}


def test_a_faded_concept_is_held_back_from_graduation(cfg, home, monkeypatch):
    """Next pushed 13 concepts into facts.md whose recall read faded."""
    _passed_months_ago(cfg, home, monkeypatch)
    ev = {"passed": ["a:one", "a:two"], "suspect": [], "not retained": [], "not breadth-tested": [],
          "drilled solo": []}
    monkeypatch.setattr(G.L, "graduation_evidence", lambda *a, **k: ev)
    g = G.graduation(cfg, "net")
    assert g["candidates"] == [] and sorted(g["faded"]) == ["a:one", "a:two"]


def test_mastery_labels_credit_with_no_banked_question(cfg, home, monkeypatch, capsys):
    """Three self-graded oks on a never-taught concept read mastered with no label."""
    make_topic(cfg, home, "g", ["chords :: open chords :: G C D"])
    for d in ("2030-03-06", "2030-03-08", "2030-03-20"):
        at(monkeypatch, d)
        L.record(cfg, "g", "chords:open-chords", "ok", quiet=True)
    _, out = run(home, "mastery", "g", capsys=capsys)
    assert "no banked question" in out.out
    (home / "topics" / "g" / "questions.md").write_text("## chords:open-chords\n")   # a heading, no question
    _, out = run(home, "mastery", "g", capsys=capsys)
    assert "no banked question" in out.out


def test_a_claimed_pass_is_shown_beside_what_the_record_holds(cfg, home, monkeypatch, capsys):
    """A pass on a topic at 0/N mastered printed a credential and nothing else."""
    make_topic(cfg, home, "py", ["b :: loops :: for", "b :: funcs :: def"], outlets=("career",))
    at(monkeypatch, "2030-03-01")
    run(home, "cert", "exam-date", "py", "--set", "2030-04-01")
    at(monkeypatch, "2030-03-20")
    _, out = run(home, "cert", "passed", "py", "--on", "2030-03-19", capsys=capsys)
    assert "your record here does not show it yet: 0/2 mastered" in out.out


def test_the_no_bank_warning_is_said_once_per_concept(cfg, home, monkeypatch, capsys):
    """The 'bank it' warning on every record."""
    make_topic(cfg, home, "t", ["d :: c :: x"])
    at(monkeypatch, "2030-03-02")
    _, first = run(home, "record", "t", "d:c", "ok", capsys=capsys)
    at(monkeypatch, "2030-03-06")
    _, second = run(home, "record", "t", "d:c", "ok", capsys=capsys)
    assert "no banked question" in first.err and "no banked question" not in second.err


def test_overdue_reviews_say_how_late(cfg, home, monkeypatch, capsys):
    """Overdue items showed only a past date."""
    make_topic(cfg, home, "t", ["d :: c :: x"])
    at(monkeypatch, "2030-03-02")
    L.record(cfg, "t", "d:c", "miss", quiet=True)
    at(monkeypatch, "2030-05-02")
    (row,) = L.due_data(cfg, "t")["topics"][0]["rows"]
    assert row["due"] == "2030-03-03" and row["days_late"] == 60


def test_calibration_names_no_verdict_from_three_answers(cfg, home, monkeypatch, capsys):
    """OVERCONFIDENT from three answers, while misconceptions says too few."""
    make_topic(cfg, home, "t", ["d :: c :: x"])
    for d in ("2030-03-02", "2030-03-04", "2030-03-06"):
        at(monkeypatch, d)
        L.record(cfg, "t", "d:c", "miss", confidence="high", quiet=True)
    _, out = run(home, "calibration", "t", capsys=capsys)
    assert "OVERCONFIDENT" not in out.out and "too few for a verdict" in out.out


# --- recheck follows the topic focus; mastery names an unbanked heading ------------------------------

def test_recheck_honors_the_topic_focus(cfg, home, monkeypatch):
    """A faded passed cert hijacked `next --topic other`."""
    from kenloop import loop as LP
    from test_views import _passed_months_ago
    _passed_months_ago(cfg, home, monkeypatch)
    make_topic(cfg, home, "mine", ["a :: two :: y"])
    assert {e["rule"]: e for e in LP.evaluate(cfg)}["recheck"]["status"] == "fired"
    assert {e["rule"]: e for e in LP.evaluate(cfg, topic="mine")}["recheck"]["status"] != "fired"


def test_every_board_json_field_is_documented(cfg, web):
    section = doc_section("board --json")
    named = set(re.findall(r"`(\w+)`", section))
    (web / "concepts.json").write_text("{not json")
    L.plan(cfg, "history")
    d = V.board_data(cfg)
    keys = set(d) | {k for r in d["topics"] for k in r} | {k for x in d["damaged"] for k in x}
    assert d["topics"] and d["damaged"] and keys <= named, f"undocumented: {sorted(keys - named)}"


def test_every_due_json_field_is_documented(cfg, home, monkeypatch):
    section = doc_section("due [SLUG] --json")
    named = set(re.findall(r"`(\w+)`", section))
    make_topic(cfg, home, "t", ["d :: c :: x"])
    at(monkeypatch, "2030-03-02")
    L.record(cfg, "t", "d:c", "miss", quiet=True)
    at(monkeypatch, "2030-05-02")
    d = L.due_data(cfg)
    rows = [r for t in d["topics"] for r in t["rows"]]
    keys = set(d) | {k for t in d["topics"] for k in t} | {k for r in rows for k in r} \
        | {k for r in rows for k in (r["reteach"] or {})}
    assert rows and keys <= named, f"undocumented: {sorted(keys - named)}"


def test_every_mastery_json_field_is_documented(cfg, web):
    section = doc_section("mastery SLUG --json")
    named = set(re.findall(r"`(\w+)`", section))
    d = V.mastery_data(cfg, "web")
    keys = set(d) | {k for c in d["concepts"] for k in c}
    assert keys <= named, f"undocumented: {sorted(keys - named)}"


def test_every_session_json_field_is_documented(cfg, home):

    from kenloop import session as SS
    from kenloop import gaps as GP
    section = doc_section("session SLUG --json")
    named = set(re.findall(r"`(\w+)`", section))
    make_topic(cfg, home, "t", ["d :: c :: x", "d :: e :: y"])
    run(home, "settings", "t", "--intent", "understand")
    run(home, "taught", "t", "d:c")
    run(home, "trail", "t", "d:c")
    run(home, "focus", "t")
    GP.gap(cfg, "t", "-", "a miss", kind="process")
    (home / "profile.md").write_text("# Learner profile\n\nUpdated: 2030-03-01\n\n## Who\n\nx\n")
    d = SS.session_data(cfg, "t")
    keys = set(d)
    for k in ("focus", "taught", "tutor_gaps", "profile", "next"):
        keys |= set(d[k] or {})
    keys |= {k for s in d["trail"] for k in s} | {k for g in d["tutor_gaps"]["last"] for k in g}
    ip = d["in_play"]
    keys |= set(ip) | {k for r in ip["ideas"] for k in r} | {k for t in ip["taught_today"] for k in t}
    assert d["trail"] and d["tutor_gaps"]["last"] and ip["taught_today"], d
    assert keys <= named, f"undocumented: {sorted(keys - named)}"
    # the parts this home leaves empty are named too
    assert {"rungs", "start", "chosen", "climbing", "empty_rungs", "argv", "why", "name", "how",
            "pull_up_first", "source", "gap", "rests_on"} <= named


def test_mastery_json_carries_the_log_verdict(cfg, home, monkeypatch, capsys):
    """mastery --json was a clean-looking document on a damaged log; only the exit code said 2."""
    make_topic(cfg, home, "m", ["a :: Alpha :: x"])
    L.record(cfg, "m", "a:alpha", "ok", quiet=True)
    with open(home / "topics" / "m" / "log.jsonl", "a") as f:
        f.write("{not json\n")
    code, out = run(home, "mastery", "m", "--json", capsys=capsys)
    d = json.loads(out.out)
    assert code == d["code"] == d["log"]["code"] == 2 and d["log"]["damaged_rows"] == 1
    assert out.out.lstrip().startswith("{")                  # the warning stays on stderr


def test_a_syllabus_never_synced_reads_as_not_evaluable_everywhere(cfg, home, capsys):
    """Lines written to syllabus.md without `ken sync`: due said 0 due, doctor CLEAN, board 0%."""
    make_topic(cfg, home, "z", ["d :: a :: x"])
    syl = home / "topics" / "z" / "syllabus.md"
    syl.write_text(syl.read_text() + "- d :: b :: y\n")
    code, out = run(home, "due", "z", "--json", capsys=capsys)
    d = json.loads(out.out)
    assert code == d["code"] == 2 and d["topics"][0]["log"]["unsynced"] == ["d:b"] and "ken sync z" in out.err
    code, out = run(home, "doctor", "--json", capsys=capsys)
    assert code == 2 and any(i["kind"] == "unsynced" for i in json.loads(out.out)["items"])
    code, out = run(home, "next", "--json", capsys=capsys)
    assert json.loads(out.out)["argv"][1:] == ["sync", "z"]
    run(home, "sync", "z")
    code, out = run(home, "board", "--json", capsys=capsys)
    assert code == 0 and json.loads(out.out)["topics"][0]["exam_scope"] == 2


def test_a_blind_spot_needs_ranges_that_do_not_meet():
    from kenloop.core.views import _blind_spot
    assert _blind_spot({"recall": [0, 4], "applied": [4, 7]}) is None        # lower, but four answers say little
    assert _blind_spot({"recall": [1, 12], "applied": [11, 12]}) == "recall"
