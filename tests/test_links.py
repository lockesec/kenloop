"""Lens model stage 1: levels on topics and lines, and links between topics (links.jsonl).
Stage 0 (2026-12-04): the learner read every cross-topic pair as a higher-level topic holding a cert
slice, never as identity; the direction follows the two levels."""
import json

import pytest

from kenloop import links as LK
from kenloop.core import learn as L
from kenloop.core.errors import NotEvaluable, UsageError

from conftest import at, doc_section, lens, lens_row, links_view, make_topic, run


@pytest.fixture
def t(cfg, home):
    make_topic(cfg, home, "cert", ["gen :: how models work :: describe it :: same:gm",
                              "svc :: service names :: the portal"], level="beginner")
    make_topic(cfg, home, "deep", ["lang :: attention :: next token from context :: same:gm",
                              "lang :: sampling :: temperature"], level="landscape")
    make_topic(cfg, home, "peer", ["q :: query chaining :: operators"], level="beginner")
    return home


def test_a_line_level_overrides_its_topic(cfg, t):
    make_topic(cfg, t, "mix", ["a :: paths :: attack paths :: level:landscape", "b :: mapping :: technique ids"],
          level="intermediate")
    cons = L.load_state(cfg, "mix")["concepts"]
    assert LK.level_of(cfg, "mix", "a:paths") == "landscape"
    assert LK.level_of(cfg, "mix", "b:mapping") == "intermediate"
    assert cons["a:paths"]["level"] == "landscape"
    with pytest.raises(UsageError):
        L.parse_syllabus("## Concepts\n- a :: x :: y :: level:expert\n")


def test_contains_takes_its_direction_from_the_levels_not_the_order_typed(cfg, t, capsys):
    run(t, "link", "cert/how models work", "deep/attention", "--why", "attention is how")
    (v,) = LK.state(cfg).values()
    assert (v["a"], v["b"], v["rel"], v["confirmed"]) == ("deep/lang:attention", "cert/gen:how-models-work",
                                                          "contains", True)
    code, got = run(t, "link", "cert/gen:how-models-work", "peer/q:query-chaining", "--why", "x", capsys=capsys)
    assert code == 64 and "peers are related" in got.err
    code, got = run(t, "link", "cert/gen:how-models-work", "peer/q:query-chaining", "--rel", "related",
                    "--why", "same level", capsys=capsys)
    assert code == 0


def test_contains_is_refused_when_a_level_is_missing(cfg, t, capsys):
    make_topic(cfg, t, "bare", ["x :: thing :: no level"])
    code, got = run(t, "link", "bare/thing", "deep/attention", "--why", "w", capsys=capsys)
    assert code == 64 and "no level on bare" in got.err


def test_a_tutor_link_is_a_proposal_until_the_learner_confirms(cfg, t, capsys):
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w", "--by", "tutor")
    assert LK.links(cfg, confirmed_only=True)[0] == []
    _, d = links_view(t, capsys, "--pending")
    (v,) = d["links"]
    assert (v["confirmed"], v["proposed_by"], d["proposed"]) == (False, "tutor", 1)
    run(t, "links", "--confirm", "cert/how models work", "deep/attention")
    (v,) = LK.links(cfg, confirmed_only=True)[0]
    assert v["confirmed"] and v["rel"] == "contains"


def test_retract_ends_the_link_and_a_later_link_starts_again(cfg, t):
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    run(t, "link", "deep/attention", "cert/how models work", "--retract", "--why", "too loose")
    assert LK.state(cfg) == {}
    run(t, "link", "deep/attention", "cert/how models work", "--why", "back")
    assert len(LK.state(cfg)) == 1


def test_a_renamed_or_moved_end_still_resolves(cfg, t, capsys):
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    syl = t / "topics" / "deep" / "syllabus.md"
    syl.write_text(syl.read_text().replace("lang :: attention ::", "lang :: attention and position ::"))
    assert run(t, "rename", "deep", "lang:attention", "lang:attention-and-position")[0] == 0
    (v,) = LK.links(cfg)[0]
    assert v["ra"] == ("deep", "lang:attention-and-position")
    _, d = links_view(t, capsys)
    assert d["links"][0]["a"] == "deep/lang:attention-and-position"
    assert d["links"][0]["written"]["a"] == "deep/lang:attention"
    make_topic(cfg, t, "deeper", ["lang :: other :: x"], level="landscape")
    assert run(t, "move", "deep", "lang:attention-and-position", "deeper")[0] == 0
    (v,) = LK.links(cfg)[0]
    assert v["ra"][0] == "deeper" and v["confirmed"]
    run(t, "link", "deeper/attention and position", "cert/how models work", "--retract", "--why", "by new name")
    assert LK.state(cfg) == {}


def test_an_end_that_no_longer_resolves_is_reported_not_dropped(cfg, t, capsys):
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    (t / "topics" / "deep" / "syllabus.md").write_text("## Concepts\n- lang :: sampling :: temperature\n")
    state = L.load_state(cfg, "deep")
    state["concepts"].pop("lang:attention")
    L.save_state(cfg, "deep", state)
    rows, problems = LK.links(cfg)
    assert rows == [] and problems and "not a concept there" in problems[0]
    code, d = links_view(t, capsys)
    assert code == d["code"] == 2 and d["links"] == [] and "not a concept there" in d["problems"][0]


def test_doctor_names_a_contains_link_the_levels_now_contradict(cfg, t):
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    run(t, "settings", "deep", "--level", "beginner")
    assert any("levels now read beginner over beginner" in m for _, m in LK.doctor(cfg))


def test_from_same_proposes_by_level_and_never_writes_without_apply(cfg, t, capsys):
    _, got = run(t, "links", "--from-same", capsys=capsys)
    assert "would propose: deep/lang:attention contains cert/gen:how-models-work (same:gm)" in got.out
    assert LK.state(cfg) == {}
    run(t, "links", "--from-same", "--apply")
    (v,) = LK.state(cfg).values()
    assert v["proposed_by"] == "tutor" and not v["confirmed"]
    _, got = run(t, "links", "--from-same", capsys=capsys)
    assert "0 link(s)" in got.out


def test_a_damaged_line_is_not_evaluable(cfg, t, capsys):
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    with open(t / "links.jsonl", "a") as f:
        f.write(json.dumps({"date": "2030-03-20", "op": "link", "a": "x", "b": "y"}) + "\n")
    with pytest.raises(NotEvaluable):
        LK.state(cfg)
    assert LK.doctor(cfg)[0][0] == "NOT EVALUABLE"


def test_from_same_proposes_a_higher_cert_as_holding_the_lower_one(cfg, t, capsys):
    """Sec+ -> CySA+: the higher cert builds on the lower where they meet."""
    make_topic(cfg, t, "cysa", ["c :: crypto in operations :: x :: same:cr"], level="intermediate")
    make_topic(cfg, t, "secplus", ["c :: crypto basics :: y :: same:cr"], level="beginner")
    _, got = run(t, "links", "--from-same", capsys=capsys)
    assert "would propose: cysa/c:crypto-in-operations contains secplus/c:crypto-basics (same:cr)" in got.out


def test_from_same_proposes_two_certs_at_one_tier_as_related(cfg, t, capsys):
    make_topic(cfg, t, "sc200", ["c :: hunting :: x :: same:h"], level="intermediate")
    make_topic(cfg, t, "cysa", ["c :: threat hunting :: y :: same:h"], level="intermediate")
    _, got = run(t, "links", "--from-same", capsys=capsys)
    assert "related" in [ln for ln in got.out.splitlines() if "same:h" in ln][0]


def test_lens_shows_cover_from_above_and_a_partial_from_below(cfg, t, capsys, monkeypatch):
    """Stage 2 rulings: covered is shown, still asked; going up is partial only."""
    monkeypatch.setenv("KENLOOP_TODAY", "2030-02-01")
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    assert run(t, "cert", "exam-date", "cert", "--set", "2030-02-20")[0] == 0
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-01")
    L.record(cfg, "deep", "lang:attention", "ok", quiet=True)
    r = lens_row(lens(t, capsys, "cert")[1], "how-models-work")
    assert (r["status"], r["band"], r["covered"]["from"]) == ("covered", "fresh", "deep/lang:attention")

    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-02")
    L.record(cfg, "cert", "gen:how-models-work", "ok", quiet=True)
    r = lens_row(lens(t, capsys, "deep")[1], "attention")
    assert (r["status"], r["band"]) == ("held here", "fresh")         # its own recall
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-03")
    L.record(cfg, "deep", "lang:attention", "miss", quiet=True)   # now only the slice holds
    assert run(t, "cert", "passed", "cert", "--on", "2030-02-20")[0] == 0
    r = lens_row(lens(t, capsys, "deep")[1], "attention")
    assert r["status"] == "partial" and [(p["topic"], p["passed"]) for p in r["parts_held"]] == [("cert", "2030-02-20")]


def test_lens_reads_a_link_the_levels_contradict_as_not_evaluable(cfg, t, capsys):
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    run(t, "settings", "deep", "--level", "beginner")
    code, d = lens(t, capsys, "cert")
    assert code == 2 and d["problems"] and d["counts"]["covered"] == 0


def test_lens_shows_borrowed_evidence_fading_with_time(cfg, t, capsys, monkeypatch):
    """Grey is a number: the same held slice reads fresh the day after, faded months on."""
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-01")
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    L.record(cfg, "cert", "gen:how-models-work", "ok", quiet=True)
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-02")
    r = lens_row(lens(t, capsys, "deep")[1], "attention")
    assert (r["status"], r["band"]) == ("partial", "fresh") and "last reviewed 2030-03-01" in r["parts_held"][0]["text"]
    monkeypatch.setenv("KENLOOP_TODAY", "2030-09-01")
    d = lens(t, capsys, "deep")[1]
    r = lens_row(d, "attention")
    assert (r["status"], r["band"], r["action"]) == ("partial", "faded", "re-check") and d["borrowed"] == {"faded": 1}


def test_recall_now_is_absent_not_zero_without_a_schedule(cfg, t):
    from kenloop.core import height as HT
    assert HT.recall_now(cfg, "cert", "gen:how-models-work") == (None, "")
    assert "UNMEASURED" in HT.recall_text(None, "")


def test_lens_says_the_links_are_a_map_from_use_never_complete(cfg, t, capsys):
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    d = lens(t, capsys, "deep")[1]
    assert d["linked"] == 1 and sum(d["counts"].values()) == 2


# --- the lens and the links ledger: damage lends nothing ---------------------------------------------

def test_a_link_row_from_the_future_is_damage(cfg, home, monkeypatch):
    """A link dated 2099 was accepted."""
    make_topic(cfg, home, "a", ["x :: one :: y"], level="advanced")
    make_topic(cfg, home, "b", ["x :: two :: y"], level="beginner")
    with open(home / "links.jsonl", "a") as f:
        f.write(json.dumps({"date": "2099-01-01", "op": "link", "a": "a/x:one", "b": "b/x:two", "rel": "contains",
                            "by": "learner", "why": "w"}) + "\n")
    assert run(home, "links")[0] == 2


def test_lens_reads_a_concept_just_missed_as_missed_not_fresh(cfg, home, monkeypatch, capsys):
    """Right after a miss the lens read '[held here, fresh] 100%' (FSRS puts recall at 1 on the
    day of any review, a miss included)."""
    make_topic(cfg, home, "net", ["a :: subnetting :: cidr"])
    for d in ("2030-01-05", "2030-01-08", "2030-01-20", "2030-03-10"):
        at(monkeypatch, d)
        L.record(cfg, "net", "a:subnetting", "ok", quiet=True)
    at(monkeypatch, "2031-01-10")
    L.record(cfg, "net", "a:subnetting", "miss", quiet=True)
    r = lens_row(lens(home, capsys, "net")[1], "subnetting")
    assert (r["band"], r["action"]) == ("missed", "re-teach")            # still held here, by its height


def test_lens_lends_nothing_from_a_topic_whose_record_is_damaged(cfg, home, monkeypatch, capsys):
    """Lens lent '[covered, fresh]' from a topic doctor and validate flagged."""
    make_topic(cfg, home, "hi", ["a :: whole :: x"], level="advanced")
    make_topic(cfg, home, "lo", ["a :: slice :: x"], level="beginner")
    at(monkeypatch, "2030-03-01")
    run(home, "link", "hi/a:whole", "lo/a:slice", "--why", "w")
    L.record(cfg, "hi", "a:whole", "ok", quiet=True)
    at(monkeypatch, "2030-03-20")
    with open(home / "topics" / "hi" / "log.jsonl", "a") as f:
        f.write("{not json\n")
    code, d = lens(home, capsys, "lo")
    assert code == 2 and d["counts"]["covered"] == 0 and any(p.startswith("hi:") for p in d["problems"])


def test_validate_fails_a_damaged_links_ledger_like_links_and_doctor_do(cfg, home, capsys):
    """Validate exited 0 on links.jsonl with an unknown rel."""
    make_topic(cfg, home, "a", ["x :: one :: y"])
    (home / "links.jsonl").write_text(json.dumps({"date": "2030-03-01", "op": "link", "a": "a/x:one",
                                                  "b": "a/x:one", "rel": "bogus"}) + "\n")
    code, out = run(home, "validate", capsys=capsys)
    assert code == 2 and "0 failure(s), 0 warning(s), 0 damaged" not in out.out


# --- a second relation on a pair, direction, and the lens key and best holder ------------------------

def _two(cfg, home):
    make_topic(cfg, home, "alpha", ["d :: two :: x"])
    make_topic(cfg, home, "beta", ["d :: y :: x"])


def test_a_second_relation_on_a_pair_is_its_own_link(cfg, home, monkeypatch, capsys):
    """State() keyed (a, b) without rel, so a 'before' proposed after a 'related' was swallowed
    and confirming it confirmed the 'related' instead."""
    from kenloop import links as K
    _two(cfg, home)
    at(monkeypatch, "2030-03-01")
    K.link(cfg, "alpha/d:two", "beta/d:y", "w", rel="related", by="tutor")
    K.link(cfg, "alpha/d:two", "beta/d:y", "w", rel="before", by="tutor")
    rels = sorted(v["rel"] for v in K.state(cfg).values())
    assert rels == ["before", "related"]
    K.link(cfg, "alpha/d:two", "beta/d:y", "w", rel="before")          # the learner confirms 'before'
    st = {v["rel"]: v["confirmed"] for v in K.state(cfg).values()}
    assert st == {"before": True, "related": False}


def test_a_before_link_is_directional(cfg, home, monkeypatch, capsys):
    from kenloop import links as K
    _two(cfg, home)
    at(monkeypatch, "2030-03-01")
    K.link(cfg, "alpha/d:two", "beta/d:y", "w", rel="before")
    capsys.readouterr()
    with __import__("pytest").raises(Exception, match="contradicts"):
        K.link(cfg, "beta/d:y", "alpha/d:two", "w", rel="before")


def test_lens_shows_before_from_each_side(cfg, home, monkeypatch, capsys):
    """The target of 'A before B' read 'before A' (backwards)."""
    _two(cfg, home)
    at(monkeypatch, "2030-03-01")
    run(home, "link", "alpha/d:two", "beta/d:y", "--rel", "before", "--why", "w")
    assert lens_row(lens(home, capsys, "beta")[1], "y")["peers"] == [{"rel": "after", "topic": "alpha", "concept": "d:two"}]
    peers = [p for r in lens(home, capsys, "alpha")[1]["lines"] for p in r["peers"]]
    assert {"rel": "before", "topic": "beta", "concept": "d:y"} in peers


def test_the_lens_prints_its_key_and_links_does_not(cfg, home, monkeypatch, capsys):
    _two(cfg, home)
    _, out = run(home, "lens", "alpha", capsys=capsys)
    assert "key:" in out.out and "fresh / fading / faded" in out.out
    _, out = run(home, "links", capsys=capsys)
    assert "fresh / fading / faded" not in out.out


def test_the_lens_picks_the_holder_most_likely_still_held(cfg, home, monkeypatch, capsys):
    """The sort key put 'missed' above 'fresh', so the worst holder was shown."""
    make_topic(cfg, home, "lo", ["a :: slice :: x"])
    make_topic(cfg, home, "h1", ["a :: whole :: x"])
    make_topic(cfg, home, "h2", ["a :: whole :: x"])
    run(home, "settings", "lo", "--level", "beginner")
    for t in ("h1", "h2"):
        run(home, "settings", t, "--level", "advanced")
    at(monkeypatch, "2030-03-01")
    for t in ("h1", "h2"):
        run(home, "link", f"{t}/a:whole", "lo/a:slice", "--why", "w")
    for d in ("2030-03-01", "2030-03-05", "2030-03-12"):
        at(monkeypatch, d)
        for t in ("h1", "h2"):
            L.record(cfg, t, "a:whole", "ok", quiet=True)
    at(monkeypatch, "2030-03-13")
    L.record(cfg, "h2", "a:whole", "miss", quiet=True)             # h2 now missed; h1 fresh
    r = lens_row(lens(home, capsys, "lo")[1], "slice")
    assert (r["status"], r["band"], r["covered"]["from"]) == ("covered", "fresh", "h1/a:whole")



def test_every_lens_json_field_is_documented(cfg, home, monkeypatch, capsys):
    import re
    section = doc_section("lens SLUG --json")
    named = set(re.findall(r"`(\w+)`", section))
    make_topic(cfg, home, "lo", ["a :: slice :: x"])
    make_topic(cfg, home, "hi", ["a :: whole :: x"])
    run(home, "settings", "lo", "--level", "beginner")
    run(home, "settings", "hi", "--level", "advanced")
    at(monkeypatch, "2030-03-01")
    run(home, "link", "hi/a:whole", "lo/a:slice", "--why", "w")
    for day in ("2030-03-01", "2030-03-05", "2030-03-12"):
        at(monkeypatch, day)
        L.record(cfg, "hi", "a:whole", "ok", quiet=True)
    d = LK.lens_data(cfg, "lo")
    r = lens_row(d, "slice")
    keys = set(d) | set(r) | set(r["here"]) | set(r["covered"])
    assert keys <= named, f"undocumented: {sorted(keys - named)}"
    held = lens_row(LK.lens_data(cfg, "hi"), "whole")        # the lower slice's side has no cover
    assert held["covered"] is None and held["parts_held"] == []
    # the parts this home leaves empty: their row shapes are named too
    assert {"topic", "concept", "height", "label", "depth", "band", "text", "passed", "rel"} <= named


def test_links_json_fields_are_documented(cfg, t, capsys):
    import re
    section = doc_section("links [TOPIC] --json")
    named = set(re.findall(r"`(\w+)`", section))
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w", "--by", "tutor")
    run(t, "links", "--confirm", "cert/how models work", "deep/attention")
    _, d = links_view(t, capsys, "cert")
    keys = set(d) | set(d["links"][0])
    assert keys <= named, f"undocumented: {sorted(keys - named)}"
    assert d["links"][0]["confirmed_on"] and d["confirmed"] == 1


def test_links_json_is_refused_with_the_writing_verbs(cfg, t, capsys):
    assert run(t, "links", "--from-same", "--json", capsys=capsys)[0] == 64
