"""Lens model stage 1: levels on topics and lines, and links between topics (links.jsonl).
Stage 0 (2026-12-04): the learner read every cross-topic pair as a higher-level topic holding a cert
slice, never as identity; the direction follows the two levels."""
import json

import pytest

from kenloop import links as LK
from kenloop.core import learn as L
from kenloop.core.errors import NotEvaluable, UsageError

from conftest import run


def topic(cfg, home, slug, lines, level=""):
    L.plan(cfg, slug)
    (home / "topics" / slug / "syllabus.md").write_text("## Concepts\n" + "".join(f"- {x}\n" for x in lines))
    L.sync(cfg, slug, quiet=True)
    if level:
        run(home, "settings", slug, "--level", level)


@pytest.fixture
def t(cfg, home):
    topic(cfg, home, "cert", ["gen :: how models work :: describe it :: same:gm",
                              "svc :: service names :: the portal"], level="beginner")
    topic(cfg, home, "deep", ["lang :: attention :: next token from context :: same:gm",
                              "lang :: sampling :: temperature"], level="landscape")
    topic(cfg, home, "peer", ["q :: query chaining :: operators"], level="beginner")
    return home


def test_a_line_level_overrides_its_topic(cfg, t):
    topic(cfg, t, "mix", ["a :: paths :: attack paths :: level:landscape", "b :: mapping :: technique ids"],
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
    topic(cfg, t, "bare", ["x :: thing :: no level"])
    code, got = run(t, "link", "bare/thing", "deep/attention", "--why", "w", capsys=capsys)
    assert code == 64 and "no level on bare" in got.err


def test_a_tutor_link_is_a_proposal_until_the_learner_confirms(cfg, t, capsys):
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w", "--by", "tutor")
    assert LK.links(cfg, confirmed_only=True)[0] == []
    _, got = run(t, "links", "--pending", capsys=capsys)
    assert "proposed by tutor" in got.out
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
    _, got = run(t, "links", capsys=capsys)
    assert "written deep/lang:attention" in got.out
    topic(cfg, t, "deeper", ["lang :: other :: x"], level="landscape")
    assert run(t, "move", "deep", "lang:attention-and-position", "deeper")[0] == 0
    (v,) = LK.links(cfg)[0]
    assert v["ra"][0] == "deeper" and v["confirmed"]
    run(t, "link", "deeper/attention and position", "cert/how models work", "--retract", "--why", "by new name")
    assert LK.state(cfg) == {}


def test_an_end_that_no_longer_resolves_is_reported_not_dropped(cfg, t, capsys):
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    (t / "topics" / "deep" / "syllabus.md").write_text("## Concepts\n- lang :: sampling :: temperature\n")
    state = L.load_state(cfg, "deep"); state["concepts"].pop("lang:attention"); L.save_state(cfg, "deep", state)
    rows, problems = LK.links(cfg)
    assert rows == [] and problems and "not a concept there" in problems[0]
    code, _ = run(t, "links", capsys=capsys)
    assert code == 2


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
    topic(cfg, t, "cysa", ["c :: crypto in operations :: x :: same:cr"], level="intermediate")
    topic(cfg, t, "secplus", ["c :: crypto basics :: y :: same:cr"], level="beginner")
    _, got = run(t, "links", "--from-same", capsys=capsys)
    assert "would propose: cysa/c:crypto-in-operations contains secplus/c:crypto-basics (same:cr)" in got.out


def test_from_same_proposes_two_certs_at_one_tier_as_related(cfg, t, capsys):
    topic(cfg, t, "sc200", ["c :: hunting :: x :: same:h"], level="intermediate")
    topic(cfg, t, "cysa", ["c :: threat hunting :: y :: same:h"], level="intermediate")
    _, got = run(t, "links", "--from-same", capsys=capsys)
    assert "related" in [l for l in got.out.splitlines() if "same:h" in l][0]


def test_lens_shows_cover_from_above_and_a_partial_from_below(cfg, t, capsys, monkeypatch):
    """Stage 2 rulings: covered is shown, still asked; going up is partial only."""
    monkeypatch.setenv("KENLOOP_TODAY", "2030-02-01")
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    assert run(t, "cert", "exam-date", "cert", "--set", "2030-02-20")[0] == 0
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-01")
    L.record(cfg, "deep", "lang:attention", "ok", quiet=True)
    _, got = run(t, "lens", "cert", capsys=capsys)
    line = next(x for x in got.out.splitlines() if "how models work" in x)
    assert line.startswith("  [covered, fresh]") and "covered from deep/lang:attention" in line and "still asked" in line

    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-02")
    L.record(cfg, "cert", "gen:how-models-work", "ok", quiet=True)
    _, got = run(t, "lens", "deep", capsys=capsys)
    line = next(x for x in got.out.splitlines() if x.startswith("  [") and "attention" in x)
    assert line.startswith("  [held here, fresh]")                      # its own recall
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-03")
    L.record(cfg, "deep", "lang:attention", "miss", quiet=True)   # now only the slice holds
    assert run(t, "cert", "passed", "cert", "--on", "2030-02-20")[0] == 0
    _, got = run(t, "lens", "deep", capsys=capsys)
    line = next(x for x in got.out.splitlines() if x.startswith("  [") and "attention" in x)
    assert line.startswith("  [partial, ") and "cert part held" in line and "cert passed 2030-02-20" in line
    assert "the rest UNMEASURED" in line


def test_lens_reads_a_link_the_levels_contradict_as_not_evaluable(cfg, t, capsys):
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    run(t, "settings", "deep", "--level", "beginner")
    code, got = run(t, "lens", "cert", capsys=capsys)
    assert code == 2 and "NOT EVALUABLE" in got.out and "[covered]" not in got.out


def test_lens_shows_borrowed_evidence_fading_with_time(cfg, t, capsys, monkeypatch):
    """Grey is a number: the same held slice reads fresh the day after, faded months on."""
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-01")
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    L.record(cfg, "cert", "gen:how-models-work", "ok", quiet=True)
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-02")
    _, got = run(t, "lens", "deep", capsys=capsys)
    line = next(x for x in got.out.splitlines() if x.startswith("  [") and "attention" in x)
    assert line.startswith("  [partial, fresh]") and "last reviewed 2030-03-01" in line
    monkeypatch.setenv("KENLOOP_TODAY", "2030-09-01")
    _, got = run(t, "lens", "deep", capsys=capsys)
    line = next(x for x in got.out.splitlines() if x.startswith("  [") and "attention" in x)
    assert line.startswith("  [partial, faded]") and "re-check it first" in line
    assert "a prediction, not a measurement" in got.out


def test_recall_now_is_absent_not_zero_without_a_schedule(cfg, t):
    from kenloop.core import height as HT
    assert HT.recall_now(cfg, "cert", "gen:how-models-work") == (None, "")
    assert "UNMEASURED" in HT.recall_text(None, "")


def test_lens_says_the_links_are_a_map_from_use_never_complete(cfg, t, capsys):
    run(t, "link", "deep/attention", "cert/how models work", "--why", "w")
    _, got = run(t, "lens", "deep", capsys=capsys)
    assert "links found so far: 1 line(s) of 2 linked" in got.out and "never complete" in got.out
