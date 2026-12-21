"""Curiosity entries are recorded and never graded; bridges are gated, scored, faded and kept off a pair's control."""
import json

import pytest

from kenloop import cli
from kenloop import curiosity as C
from kenloop import mcp_server as M
from kenloop.core import learn as L
from kenloop.core.errors import NotEvaluable, UsageError

from conftest import run

SYL = ("# T\n\n## Concepts\n- m :: Learning rate :: step size of gradient descent\n"
       "- m :: Loss :: what training lowers\n- m :: Momentum :: a running average of steps\n"
       "- m :: Batch size :: examples per step\n")
MAP = "both fit a curve by following the gradient of a loss"


@pytest.fixture
def t(cfg, home):
    L.plan(cfg, "ml")
    (home / "topics" / "ml" / "syllabus.md").write_text(SYL)
    L.sync(cfg, "ml", quiet=True)
    return cfg


def _day(monkeypatch, d):
    monkeypatch.setenv("KENLOOP_TODAY", d)


def test_an_entry_is_recorded_with_no_score_and_touches_no_topic(t, home):
    before = {p: p.read_bytes() for p in (home / "topics").rglob("*") if p.is_file()}
    r = C.new(t, "AECI and the pace of AI", "paper", ["doi:10.1/x"], "the index", ["what is a point?"],
              ["first answer read an exponential linearly"], "the gain is unmeasured")
    assert r["id"] == 1 and not {"score", "result", "grade"} & set(r)
    assert {p: p.read_bytes() for p in (home / "topics").rglob("*") if p.is_file()} == before
    assert L.due_list(t, "ml") == []


def test_a_scored_entry_row_is_damage_not_a_grade(t, home):
    C.new(t, "x")
    with (home / C.LEDGER).open("a") as f:
        f.write(json.dumps({"date": "2030-03-20", "op": "entry", "id": 2, "title": "y", "kind": "open",
                            "sources": [], "explored": "", "questions": [], "holes": [], "adjusted": "",
                            "file": "", "score": 3}) + "\n")
    with pytest.raises(NotEvaluable):
        C.state(t)
    with pytest.raises(NotEvaluable, match="nothing appended"):
        C.new(t, "z")


def test_what_stuck_needs_an_entry_and_words(t):
    with pytest.raises(UsageError, match="no curiosity entry 1"):
        C.stuck(t, 1, "x")
    C.new(t, "x")
    with pytest.raises(UsageError, match="empty"):
        C.stuck(t, 1, "  ")
    C.stuck(t, 1, "AI is as bad as humans with exponentials")
    assert C.state(t)["entries"][1]["stuck"] == "AI is as bad as humans with exponentials"


def test_no_mapping_sentence_no_bridge(t):
    C.new(t, "x")
    with pytest.raises(UsageError, match="the gate"):
        C.bridge(t, 1, "ml/m:learning-rate", "", "far")
    b = C.bridge(t, 1, "ml/learning rate", MAP, "far")
    assert b["end"] == "ml/m:learning-rate" and b["distance"] == "far"
    with pytest.raises(UsageError, match="already has a live bridge"):
        C.bridge(t, 1, "ml/m:learning-rate", MAP, "far")


def test_a_bridge_on_the_control_arm_is_refused_and_on_the_bridged_arm_allowed(t):
    C.new(t, "x")
    p = C.pair(t, "ml/m:learning-rate", "ml/m:loss", coin=0)
    assert p["bridged"] == "ml/m:learning-rate"
    with pytest.raises(UsageError, match="control arm of pair 1"):
        C.bridge(t, 1, "ml/m:loss", MAP, "far")
    assert C.bridge(t, 1, "ml/m:learning-rate", MAP, "far")["bid"] == 1


def test_a_pair_refuses_a_concept_a_bridge_already_touched_or_another_pair_holds(t):
    C.new(t, "x")
    C.bridge(t, 1, "ml/m:momentum", MAP, "near")
    with pytest.raises(UsageError, match="already has a bridge"):
        C.pair(t, "ml/m:momentum", "ml/m:loss")
    C.pair(t, "ml/m:learning-rate", "ml/m:loss", coin=1)
    with pytest.raises(UsageError, match="already in a pair"):
        C.pair(t, "ml/m:loss", "ml/m:batch-size")


def test_the_arm_comes_from_the_coin_not_the_order_typed(t, monkeypatch):
    monkeypatch.setattr(C.secrets, "randbelow", lambda n: 1)
    assert C.pair(t, "ml/m:learning-rate", "ml/m:loss")["bridged"] == "ml/m:loss"
    monkeypatch.setattr(C.secrets, "randbelow", lambda n: 0)
    assert C.pair(t, "ml/m:momentum", "ml/m:batch-size")["bridged"] == "ml/m:momentum"


def test_a_bridge_fades_after_60_days_unless_it_lands(t, monkeypatch):
    _day(monkeypatch, "2030-01-01")
    C.new(t, "x")
    C.bridge(t, 1, "ml/m:learning-rate", MAP, "far")
    C.bridge(t, 1, "ml/m:loss", MAP, "near")
    _day(monkeypatch, "2030-01-31")
    C.used(t, 1, "landed")                 # resets bridge 1's clock
    C.used(t, 2, "unused")                 # does not reset bridge 2's
    _day(monkeypatch, "2030-03-02")        # 60 days after the start: both still live
    assert [b["faded"] for b in C.state(t)["bridges"].values()] == [False, False]
    _day(monkeypatch, "2030-03-03")        # 61 days: bridge 2 fades, bridge 1 (landed day 30) lives
    st = C.state(t)["bridges"]
    assert (st[1]["faded"], st[2]["faded"]) == (False, True)
    with pytest.raises(UsageError, match="faded"):
        C.used(t, 2, "landed")
    _day(monkeypatch, "2030-04-02")        # 61 days after the landing
    assert C.state(t)["bridges"][1]["faded"]


def test_the_bridges_view_hides_faded_ones_unless_asked(t, monkeypatch, capsys):
    _day(monkeypatch, "2030-01-01")
    C.new(t, "x")
    C.bridge(t, 1, "ml/m:loss", MAP, "near")
    _day(monkeypatch, "2030-06-01")
    capsys.readouterr()
    C.bridges_cmd(t, "ml")
    assert "no live bridges into ml" in capsys.readouterr().out
    C.bridges_cmd(t, "ml", every=True)
    assert "FADED" in capsys.readouterr().out


def test_the_score_counts_the_bridge_by_distance(t):
    C.new(t, "x")
    C.bridge(t, 1, "ml/m:learning-rate", MAP, "far")
    C.bridge(t, 1, "ml/m:loss", MAP, "near")
    C.bridge(t, 1, "ml/m:momentum", MAP, "far")
    C.used(t, 1, "unused")
    C.used(t, 1, "extended")               # the last outcome counts
    C.used(t, 2, "landed")
    sc = C.score(C.state(t))
    assert sc["far"] == {"bridges": 2, "used": 1, "unused": 0, "landed": 0, "extended": 1}
    assert sc["near"] == {"bridges": 1, "used": 1, "unused": 0, "landed": 1, "extended": 0}


def test_mde_says_what_the_pairs_could_not_see():
    assert C.mde(1) is None and C.mde(0) is None
    # two-sided .05 paired t-test, 80% power (noncentral t): the normal formula gives 1.62 and 0.63
    assert C.mde(3) == 3.27 and C.mde(20) == 0.67
    assert abs(C.mde(21) - 0.6428) < 0.002 and abs(C.mde(60) - 0.3677) < 0.002
    got = [C.mde(n) for n in range(2, 60)]
    assert got == sorted(got, reverse=True)


def test_the_board_line_shows_only_when_there_are_entries(t, home, capsys):
    capsys.readouterr()
    run(home, "board")
    assert "curiosity:" not in capsys.readouterr().out
    C.new(t, "AECI")
    run(home, "board")
    out = capsys.readouterr().out
    assert 'curiosity: 1 entry (never graded)' in out and "1 without a what-stuck line" in out
    run(home, "board", "--json")
    assert json.loads(capsys.readouterr().out)["modules"][0].startswith("curiosity: 1 entry")


def test_the_cli_round_trip(t, home, capsys):
    assert run(home, "explore", "new", "AECI", "--kind", "paper", "--source", "doi:x", "--hole", "h",
               "--stuck", "it stuck")[0] == 0
    assert run(home, "explore", "bridge", "1", "ml/m:loss", "--mapping", MAP, "--distance", "far")[0] == 0
    assert run(home, "explore", "used", "1", "landed", "--where", "printout")[0] == 0
    capsys.readouterr()
    run(home, "explore", "list")
    out = capsys.readouterr().out
    assert "what stuck: it stuck" in out and "landed (printout" in out and "far: 1 bridge(s), 1 used" in out
    with pytest.raises(UsageError, match="--distance"):
        cli.build_parser().parse_args(["explore", "bridge", "1", "ml/m:loss", "--mapping", MAP])   # no distance


def test_the_mcp_tools_build_argv_ken_accepts_and_refuse_a_bad_end():
    argv = M.b_explore_bridge({"id": 1, "concept": "ml/m:loss", "mapping": MAP, "distance": "far"})
    ns = cli.build_parser().parse_args(argv)
    assert (ns.id, ns.concept, ns.distance) == (1, "ml/m:loss", "far")
    for bad in ("ml", "ml/", "../x/y", "ml/m:loss/extra"):
        with pytest.raises(M.Refused):
            M.b_explore_bridge({"id": 1, "concept": bad, "mapping": MAP, "distance": "far"})
    with pytest.raises(M.Refused, match="missing argument: id"):
        M.b_explore_stuck({"text": "x"})
    ns = cli.build_parser().parse_args(M.b_explore_new({"title": "t", "hole": ["a", "b"], "kind": "paper"}))
    assert ns.hole == ["a", "b"] and ns.kind == "paper"


def _rec(t, monkeypatch, day, cid, result, qtype=""):
    _day(monkeypatch, day)
    L.record(t, "ml", cid, result, qtype=qtype, quiet=True)


def _teach(t, *cids):
    from kenloop.session import L as SL
    for cid in cids:
        SL.taught(t, "ml", cid, quiet=True)


def _started_pair(t, monkeypatch, teach=("m:learning-rate", "m:loss")):
    _day(monkeypatch, "2030-01-01")
    C.new(t, "x")
    C.pair(t, "ml/m:learning-rate", "ml/m:loss", coin=0)
    C.bridge(t, 1, "ml/m:learning-rate", MAP, "far")
    C.used(t, 1, "landed")
    _teach(t, *teach)


def _values(t, arm):
    v = C.outcomes(t)["pairs"][0]["values"]
    return [v[(arm, m)] for m in ("d7", "d30", "transfer")]


def test_an_answer_after_a_same_day_reteach_is_not_cold(t, monkeypatch):
    _started_pair(t, monkeypatch)
    _day(monkeypatch, "2030-01-09")
    _teach(t, "m:learning-rate")
    L.record(t, "ml", "m:learning-rate", "ok", quiet=True)
    assert _values(t, "bridged") == [None, None, None]
    _rec(t, monkeypatch, "2030-01-10", "m:learning-rate", "ok")          # the next day's first look is
    assert _values(t, "bridged") == [1.0, None, None]


def test_a_hinted_or_guessed_ok_is_worth_a_partial(t, monkeypatch):
    _started_pair(t, monkeypatch)
    _day(monkeypatch, "2030-01-09")
    L.record(t, "ml", "m:learning-rate", "ok", hint_depth=2, quiet=True)
    L.record(t, "ml", "m:loss", "ok", guess=True, quiet=True)
    assert _values(t, "bridged")[0] == _values(t, "control")[0] == 0.5


def test_one_answer_fills_one_measure_and_only_inside_its_window(t, monkeypatch):
    _started_pair(t, monkeypatch)
    _rec(t, monkeypatch, "2030-01-30", "m:learning-rate", "ok")          # day 29: the last day of d7
    _rec(t, monkeypatch, "2030-01-31", "m:loss", "ok")                   # day 30: d30, not d7
    assert _values(t, "bridged") == [1.0, None, None] and _values(t, "control") == [None, 1.0, None]
    _rec(t, monkeypatch, "2030-04-01", "m:learning-rate", "ok")          # day 90: outside every window
    _rec(t, monkeypatch, "2030-04-01", "m:loss", "ok", qtype="applied")
    assert _values(t, "bridged") == [1.0, None, None] and _values(t, "control") == [None, 1.0, None]


def test_an_arm_never_taught_is_not_compared(t, monkeypatch):
    _started_pair(t, monkeypatch, teach=("m:learning-rate",))
    _rec(t, monkeypatch, "2030-01-09", "m:learning-rate", "ok")
    _rec(t, monkeypatch, "2030-01-09", "m:loss", "miss")
    assert _values(t, "control") == [None, None, None] and C.outcomes(t)["summary"]["d7"]["n"] == 0


def test_pairs_measure_both_arms_from_the_first_offer_whatever_it_scored(t, monkeypatch):
    _day(monkeypatch, "2030-01-01")
    C.new(t, "x")
    C.pair(t, "ml/m:learning-rate", "ml/m:loss", coin=0)            # learning-rate is bridged
    C.pair(t, "ml/m:momentum", "ml/m:batch-size", coin=1)           # batch-size is bridged
    _teach(t, "m:learning-rate", "m:loss")
    C.bridge(t, 1, "ml/m:learning-rate", MAP, "far")
    C.bridge(t, 1, "ml/m:batch-size", MAP, "near")
    _day(monkeypatch, "2030-01-02")
    C.used(t, 1, "unused")                                          # an unused offer still starts the pair
    # pair 2 never offered: not started
    _rec(t, monkeypatch, "2030-01-05", "m:learning-rate", "ok")     # before day 7: not counted
    _rec(t, monkeypatch, "2030-01-09", "m:learning-rate", "ok")     # day 7
    _rec(t, monkeypatch, "2030-01-10", "m:loss", "partial")
    _rec(t, monkeypatch, "2030-01-11", "m:loss", "miss", qtype="applied")
    _rec(t, monkeypatch, "2030-02-01", "m:learning-rate", "partial")  # day 30
    _rec(t, monkeypatch, "2030-02-02", "m:learning-rate", "ok", qtype="applied")
    o = C.outcomes(t)
    p1, p2 = o["pairs"]
    assert p1["anchor"] == "2030-01-02" and p2["anchor"] is None
    v = p1["values"]
    assert (v[("bridged", "d7")], v[("control", "d7")]) == (1.0, 0.5)
    assert (v[("bridged", "d30")], v[("control", "d30")]) == (0.5, None)
    assert (v[("bridged", "transfer")], v[("control", "transfer")]) == (1.0, 0.0)
    s = o["summary"]
    assert s["d7"]["n"] == 1 and s["d7"]["mean_diff"] == 0.5 and s["d7"]["mde"] is None
    assert s["d30"]["n"] == 0 and s["transfer"]["wins"] == 1


def test_a_taught_or_open_book_row_is_not_a_cold_answer(t, monkeypatch):
    _day(monkeypatch, "2030-01-01")
    C.new(t, "x")
    C.pair(t, "ml/m:learning-rate", "ml/m:loss", coin=0)
    C.bridge(t, 1, "ml/m:learning-rate", MAP, "far")
    C.used(t, 1, "landed")
    _day(monkeypatch, "2030-01-09")
    L.record(t, "ml", "m:loss", "ok", mode="learn", quiet=True)
    assert C.outcomes(t)["pairs"][0]["values"][("control", "d7")] is None


def test_the_pairs_view_says_what_is_not_measured_and_withholds_a_verdict(t, home, monkeypatch, capsys):
    _day(monkeypatch, "2030-01-01")
    C.new(t, "x")
    C.pair(t, "ml/m:learning-rate", "ml/m:loss", coin=0)
    capsys.readouterr()
    assert run(home, "explore", "pairs")[0] == 0
    assert "not started" in capsys.readouterr().out
    C.bridge(t, 1, "ml/m:learning-rate", MAP, "far")
    C.used(t, 1, "landed")
    run(home, "explore", "pairs")
    out = capsys.readouterr().out
    assert "d7 -/-" in out and "no complete pair yet" in out


# --- a bridge or a pair keeps meaning the same concept -----------------------------------------------

def _move_loss(t, home):
    L.plan(t, "other")
    (home / "topics" / "other" / "syllabus.md").write_text("# O\n\n## Concepts\n- m :: Zed :: z\n")
    L.sync(t, "other", quiet=True)
    L.move(t, "ml", "m:loss", "other")


def test_a_bridge_follows_a_rename_and_a_move(t, home):
    C.new(t, "x")
    C.bridge(t, 1, "ml/m:loss", MAP, "far")
    (home / "topics" / "ml" / "syllabus.md").write_text(SYL.replace("Loss ::", "Cost value ::"))
    L.rename(t, "ml", "m:loss", "m:cost-value")
    b = C.state(t)["bridges"][1]
    assert b["now"] == "ml/m:cost-value" and not b["gone"]


def test_moving_the_control_concept_does_not_open_it_to_a_bridge(t, home, capsys):
    C.new(t, "x")
    C.pair(t, "ml/m:learning-rate", "ml/m:loss", coin=0)
    _move_loss(t, home)
    with pytest.raises(UsageError, match="control arm of pair 1"):
        C.bridge(t, 1, "other/m:loss", MAP, "far")


def test_a_removed_concept_is_gone_never_a_near_match(t, home, capsys):
    p = home / "topics" / "ml" / "syllabus.md"
    p.write_text(SYL + "- m :: Loss landscape :: the shape of it\n")
    L.sync(t, "ml", quiet=True)
    C.new(t, "x")
    C.bridge(t, 1, "ml/m:loss", MAP, "far")
    assert "1 live bridge" in C.board_lines(t)[0]
    p.write_text(p.read_text().replace("- m :: Loss :: what training lowers\n", ""))
    L.sync(t, "ml", quiet=True)
    b = C.state(t)["bridges"][1]
    assert b["now"] == "ml/m:loss" and b["gone"]
    capsys.readouterr()
    C.bridges_cmd(t, "ml")
    assert "no live bridges" in capsys.readouterr().out          # never offered for another concept
    C.bridges_cmd(t, "ml", every=True)
    assert "CONCEPT GONE" in capsys.readouterr().out
    assert "0 live bridge" in C.board_lines(t)[0]
    assert any("no longer resolves" in text for _l, text in C.doctor(t))


# --- absent and damaged input says so ------------------------------------------------------------------

def test_a_refused_what_stuck_line_writes_no_entry(t, home):
    for bad in ("  ", "two\nlines"):
        with pytest.raises(UsageError):
            C.new(t, "x", stuck_=bad)
        assert run(home, "explore", "new", "x", "--stuck", bad)[0] == 64
    assert not (home / C.LEDGER).exists()
    assert run(home, "explore", "new", "x", "--stuck", "it bends")[0] == 0
    assert C.state(t)["entries"][1]["stuck"] == "it bends"


def test_pairs_do_not_read_a_damaged_log_as_not_measured(t, home, capsys):
    C.new(t, "x")
    C.pair(t, "ml/m:learning-rate", "ml/m:loss", coin=0)
    C.bridge(t, 1, "ml/m:learning-rate", MAP, "far")
    C.used(t, 1, "landed")
    assert C.pairs_cmd(t) == 0
    with (home / "topics" / "ml" / "log.jsonl").open("a") as f:
        f.write("{broken\n")
    assert C.pairs_cmd(t) == 2 and "NOT EVALUABLE ml: 1 log problem(s)" in capsys.readouterr().out


def test_a_number_two_merged_machines_both_gave_is_not_read(t, home, capsys):
    C.new(t, "one")
    row = json.loads((home / C.LEDGER).read_text())
    with (home / C.LEDGER).open("a") as f:
        f.write(json.dumps({**row, "title": "two"}) + "\n")
    with pytest.raises(NotEvaluable, match="entry id 1 is on 2 rows"):
        C.state(t)
    assert C.doctor(t)[0][0] == "NOT EVALUABLE"
    code, out = run(home, "board", capsys=capsys)
    assert code == 2 and "NOT EVALUABLE curiosity" in out.out
    code, out = run(home, "board", "--json", capsys=capsys)
    d = json.loads(out.out)
    assert code == d["code"] == 2 and d["modules"][0].startswith("NOT EVALUABLE curiosity")


def test_a_row_naming_a_missing_entry_or_bridge_is_a_finding(t, home):
    C.new(t, "one")
    assert C.doctor(t) == []
    with (home / C.LEDGER).open("a") as f:
        f.write(json.dumps({"date": "2030-03-20", "op": "stuck", "id": 9, "text": "q"}) + "\n")
        f.write(json.dumps({"date": "2030-03-20", "op": "used", "bid": 7, "outcome": "landed",
                            "where": "session", "note": ""}) + "\n")
    assert [lv for lv, _t in C.doctor(t)] == ["FINDING", "FINDING"]


def _merged(home, *rows):
    with (home / C.LEDGER).open("a") as f:
        f.writelines(json.dumps({"date": "2030-01-01", **r}) + "\n" for r in rows)


def test_a_merge_that_bridges_a_control_or_shares_a_concept_is_not_compared(t, home, monkeypatch, capsys):
    _started_pair(t, monkeypatch)
    _rec(t, monkeypatch, "2030-01-09", "m:learning-rate", "ok")
    _rec(t, monkeypatch, "2030-01-09", "m:loss", "miss")
    assert C.outcomes(t)["summary"]["d7"]["n"] == 1 and C.doctor(t) == []
    _merged(home, {"op": "bridge", "bid": 2, "id": 1, "end": "ml/m:loss", "mapping": MAP, "distance": "far", "by": "tutor"})
    assert C.outcomes(t)["summary"]["d7"]["n"] == 0
    assert any("its control ml/m:loss has bridge 2" in x for _l, x in C.doctor(t))
    C.pairs_cmd(t)
    assert "NOT COMPARED" in capsys.readouterr().out


def test_a_concept_two_machines_each_paired_is_not_compared(t, home, monkeypatch):
    _started_pair(t, monkeypatch)
    _merged(home, {"op": "pair", "pid": 2, "a": "ml/m:loss", "b": "ml/m:momentum", "bridged": "ml/m:momentum"})
    assert [p["broken"] for p in C.outcomes(t)["pairs"]] == ["ml/m:loss is in more than one pair"] * 2


def test_an_unreadable_move_ledger_is_not_a_gone_concept_and_stops_bridging_not_recording(t, home, capsys):
    C.new(t, "x")
    C.pair(t, "ml/m:learning-rate", "ml/m:loss", coin=0)
    _move_loss(t, home)
    with (home / "topics" / "ml" / "moves.jsonl").open("a") as f:
        f.write("{broken\n")
    for write in (lambda: C.bridge(t, 1, "other/m:loss", MAP, "far"),      # the control, if the move were read
                  lambda: C.pair(t, "other/m:loss", "other/m:zed")):
        with pytest.raises(NotEvaluable, match="cannot be read"):
            write()
    assert C.new(t, "y")["id"] == 2
    code, out = run(home, "explore", "list", capsys=capsys)
    assert code == 2 and "moves.jsonl" in out.out and "GONE" not in out.out
