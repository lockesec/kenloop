"""`ken session` with no topic: where things stand, choosing nothing, so the learner is asked first."""
import json
import re

from kenloop import cli
from kenloop import mcp_server as M
from kenloop.core import learn as L

from conftest import at, doc_section, make_topic, run


def _home(cfg, home, monkeypatch, capsys):
    at(monkeypatch, "2030-03-01")
    for t in ("old", "soon", "far", "plain"):
        make_topic(cfg, home, t, ["d :: c :: x"])
    for t, day in (("old", "2030-03-10"), ("soon", "2030-04-05"), ("far", "2030-09-01")):
        assert run(home, "cert", "exam-date", t, "--set", day, capsys=capsys)[0] == 0
    L.record(cfg, "plain", "d:c", "miss", quiet=True)
    assert run(home, "close", "plain", "--three", "a", "--fuzzy", "why it holds", capsys=capsys)[0] == 0
    at(monkeypatch, "2030-03-20")


def test_it_states_and_chooses_nothing(cfg, home, monkeypatch, capsys):
    _home(cfg, home, monkeypatch, capsys)
    before = {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}
    code, out = run(home, "session", capsys=capsys)
    assert code == 0 and {p: p.read_bytes() for p in home.rglob("*") if p.is_file()} == before
    assert "4 topic(s) on the schedule, no focus set" in out.out
    assert "last closed: plain on 2030-03-01; still fuzzy: why it holds" in out.out
    assert "old: the exam date 2030-03-10 has passed" in out.out
    assert "soon: 2030-04-05, in 16 day(s): does that date still hold?" in out.out and "2030-09-01" not in out.out
    assert "due: plain 1" in out.out and "next here" not in out.out and "ken due" not in out.out
    assert out.out.rstrip().endswith("nothing is chosen: ask what they want to do, then `ken session TOPIC`")


def test_the_json_view_holds_the_same_and_is_documented(cfg, home, monkeypatch, capsys):
    _home(cfg, home, monkeypatch, capsys)
    d = json.loads(run(home, "session", "--json", capsys=capsys)[1].out)
    assert [(x["topic"], x["days"]) for x in d["exams"]] == [("old", -10), ("soon", 16)]
    named = set(re.findall(r"`(\w+)`", doc_section("session --json")))
    keys = set(d) | set(d["last_close"]) | set(d["exams"][0]) | set(d["due"][0])
    assert keys <= named, sorted(keys - named)


def test_an_empty_home_and_a_damaged_topic_are_said(cfg, home, monkeypatch, capsys):
    code, out = run(home, "session", capsys=capsys)
    assert code == 2 and "no topics yet" in out.out
    _home(cfg, home, monkeypatch, capsys)
    (home / "topics" / "far" / "topic.json").write_text("{not json")
    code, out = run(home, "session", capsys=capsys)
    assert code == 2 and "NOT EVALUABLE far:" in out.out and "due: plain 1" in out.out


def test_the_mcp_tool_takes_no_slug():
    assert M.b_session({}) == ["session"]
    assert cli.build_parser().parse_args(M.b_session({"json": True})).slug is None
