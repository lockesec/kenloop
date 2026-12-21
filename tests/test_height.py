"""Pyramid height per idea and depth, read from the record; never set, never felt,
never credit. The depth rule: an unaided ok counts for its depth and every shallower one; a miss
counts against its depth and every deeper one."""
import pytest

from kenloop.core import height as HT
from kenloop.core import learn as L

from conftest import at, make_topic, run


def row(day, result="ok", depth="exam", mode="practice", **kw):
    return {"date": day, "concept": "c", "result": result, "depth": depth, "mode": mode, **kw}


def h(rows, depth="exam"):
    return HT.height_of(rows, depth)[0]


def test_new_heard_held_carried():
    assert h([]) == 0
    assert h([row("2030-03-01", mode="teach")]) == 1
    assert h([row("2030-03-01", mode="predict", result="miss")]) == 1
    assert h([row("2030-03-01", hint_depth=2)]) == 1                        # answered with help
    assert h([row("2030-03-01")]) == 2
    assert h([row("2030-03-01"), row("2030-03-04")]) == 2                    # two in a row, but within a week
    assert h([row("2030-03-01"), row("2030-03-09")]) == 3                    # two in a row, a week apart


def test_a_same_day_answer_after_teaching_never_raises_height():
    assert h([row("2030-03-01", mode="teach"), row("2030-03-01")]) == 1      # a repeat: short-term memory


def test_a_miss_steps_down_one_and_the_streak_re_earns_it():
    carried = [row("2030-03-01"), row("2030-03-09")]
    assert h(carried + [row("2030-03-10", "miss")]) == 2
    assert h([row("2030-03-01"), row("2030-03-02", "miss")]) == 1
    assert h(carried + [row("2030-03-10", "miss"), row("2030-03-11"), row("2030-03-19")]) == 3


def test_the_depth_rule_both_directions():
    deep_ok = [row("2030-03-01", depth="mechanism")]
    assert h(deep_ok, "exam") == 2 and h(deep_ok, "mechanism") == 2 and h(deep_ok, "first-principles") == 1
    shallow_ok = [row("2030-03-01", depth="exam")]
    assert h(shallow_ok, "mechanism") == 1                                   # says nothing about mechanism
    held = [row("2030-03-01", depth="mechanism")]
    assert h(held + [row("2030-03-02", "miss", depth="first-principles")], "exam") == 2   # deeper miss: exam stands
    assert h(held + [row("2030-03-02", "miss", depth="exam")], "mechanism") == 1          # shallower miss: breaks it


def test_old_rows_without_depth_read_their_declared_default():
    assert h([{"date": "2030-03-01", "concept": "c", "result": "ok"}], "exam") == 2
    assert h([{"date": "2030-03-01", "concept": "c", "result": "ok"}], "mechanism") == 1


@pytest.fixture
def twins(cfg, home):
    for slug, line in (("crypto", "- sym :: Symmetric :: one key :: same:sym\n"),
                       ("sec", "- g :: 1.4 Symmetric :: AES :: same:sym\n")):
        L.plan(cfg, slug)
        (home / "topics" / slug / "syllabus.md").write_text("# X\n\n## Concepts\n" + line)
        L.sync(cfg, slug, quiet=True)
    return cfg


def _levels_and_link(cfg, home, confirm=True):
    from conftest import run
    run(home, "settings", "crypto", "--level", "landscape")
    run(home, "settings", "sec", "--level", "beginner")
    run(home, "link", "crypto/sym:symmetric", "sec/g:1-dot-4-symmetric", "--why", "w",
        *(() if confirm else ("--by", "tutor")))


def test_a_shared_same_key_alone_pools_nothing(twins, monkeypatch):
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-01")
    L.record(twins, "sec", "g:1-dot-4-symmetric", "ok", quiet=True)
    assert HT.height(twins, "crypto", "sym:symmetric")[0] == 0


def test_a_holders_recall_covers_the_slice_below_and_moves_no_credit(twins, home, monkeypatch):
    import kenloop.links  # noqa: F401  (registers the cover seam, as `ken` does)
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-01")
    _levels_and_link(twins, home)
    L.record(twins, "crypto", "sym:symmetric", "ok", quiet=True)
    assert HT.height(twins, "sec", "g:1-dot-4-symmetric")[:2] == (2, "held")
    assert not L.load_state(twins, "sec")["concepts"]["g:1-dot-4-symmetric"].get("streak")


def test_a_slices_recall_never_raises_the_holder(twins, home, monkeypatch):
    import kenloop.links  # noqa: F401
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-01")
    _levels_and_link(twins, home)
    L.record(twins, "sec", "g:1-dot-4-symmetric", "ok", quiet=True)
    assert HT.height(twins, "crypto", "sym:symmetric")[0] == 0


def test_a_proposed_link_covers_nothing(twins, home, monkeypatch):
    import kenloop.links  # noqa: F401
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-01")
    _levels_and_link(twins, home, confirm=False)
    L.record(twins, "crypto", "sym:symmetric", "ok", quiet=True)
    assert HT.height(twins, "sec", "g:1-dot-4-symmetric")[0] == 0


# --- a holder that lends nothing, and why height says so ---------------------------------------------

def _lent_from_hi(cfg, home, monkeypatch):
    make_topic(cfg, home, "hi", ["a :: whole :: x"])
    make_topic(cfg, home, "lo", ["a :: slice :: x"])
    run(home, "settings", "hi", "--level", "advanced")
    run(home, "settings", "lo", "--level", "beginner")
    at(monkeypatch, "2030-03-01")
    run(home, "link", "hi/a:whole", "lo/a:slice", "--why", "w")
    for d in ("2030-03-01", "2030-03-05", "2030-03-12"):
        at(monkeypatch, d)
        L.record(cfg, "hi", "a:whole", "ok", quiet=True)
    at(monkeypatch, "2030-03-20")


def test_a_sound_holder_lends_its_evidence(cfg, home, monkeypatch):
    _lent_from_hi(cfg, home, monkeypatch)
    n, _label, why, _d = HT.height(cfg, "lo", "a:slice")
    assert n >= 2 and "not lent" not in why


def test_a_damaged_holder_lends_nothing_to_height_and_says_why(cfg, home, monkeypatch):
    """Lens refused a holder with a damaged log, but height (session) still read it as held."""
    _lent_from_hi(cfg, home, monkeypatch)
    with open(home / "topics" / "hi" / "log.jsonl", "a") as f:
        f.write("{not json\n")
    n, _label, why, _d = HT.height(cfg, "lo", "a:slice")
    assert n == 0 and "hi not lent" in why


def test_a_drifted_holder_lends_nothing_to_height(cfg, home, monkeypatch):
    _lent_from_hi(cfg, home, monkeypatch)
    state = L.load_state(cfg, "hi")
    state["concepts"]["a:whole"]["streak"] = 9           # derived state no longer matches the log
    L.save_state(cfg, "hi", state)
    n, _label, why, _d = HT.height(cfg, "lo", "a:slice")
    assert n == 0 and "drifted" in why


def test_height_lends_nothing_from_a_damaged_holder(cfg, home, monkeypatch):
    """Session reads height; the lens half is test_links' lens-lends-nothing test."""
    _lent_from_hi(cfg, home, monkeypatch)
    with open(home / "topics" / "hi" / "log.jsonl", "a") as f:
        f.write("{not json\n")
    assert HT.height(cfg, "lo", "a:slice")[0] == 0


def test_a_percent_never_disagrees_with_its_band():
    """0.696 printed '70% (faded)'."""
    assert HT.recall_text(0.696, "2030-01-01").endswith("69% (faded)")
    assert HT.recall_text(0.8996, "2030-01-01").endswith("89% (fading)")


def test_height_why_names_a_shallower_recall_that_lifted_it_to_one():
    """H rose 0 -> 1 on a shallower answer but why still read 'nothing recorded yet'."""
    rows = [{"date": "2030-01-01", "concept": "c", "result": "ok", "depth": "exam"}]
    h, why = HT.height_of(rows, "mechanism")
    assert h == 1 and "nothing recorded" not in why


def test_height_why_says_a_hinted_ok_was_not_an_unaided_recall():
    rows = [{"date": "2030-01-01", "concept": "c", "result": "ok", "hint_depth": 2}]
    h, why = HT.height_of(rows, "exam")
    assert "with help" in why and not why.startswith("ok on")


def test_a_holder_taken_out_of_its_syllabus_lends_nothing(cfg, home, monkeypatch):
    """A concept whose line was removed from syllabus.md kept its state and went on lending height
    through its links; it no longer stands for anything."""
    _lent_from_hi(cfg, home, monkeypatch)
    (home / "topics" / "hi" / "syllabus.md").write_text("## Concepts\n- a :: other :: y\n")
    n, _label, _why, _d = HT.height(cfg, "lo", "a:slice")
    assert n == 0
    from kenloop import links as K
    _found, problems = K.links(cfg)
    assert any("no longer in hi's syllabus.md" in p for p in problems)

