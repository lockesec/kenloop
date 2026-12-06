""""wide, then deep" was a skill rule only. `ken taught --overview` records the wide
pass on an idea; going down into one of its pieces before that pass is named by `trail` and `session`."""
import pytest

from kenloop.core import learn as L

from conftest import run


@pytest.fixture
def t(cfg, home):
    L.plan(cfg, "t")
    (home / "topics" / "t" / "syllabus.md").write_text(
        "## Concepts\n- d :: whole :: the big idea\n- d :: piece :: one part :: part-of:d:whole\n")
    L.sync(cfg, "t", quiet=True)
    return home


def test_going_down_into_a_piece_before_the_overview_is_named(cfg, t, capsys):
    assert L.load_state(cfg, "t")["concepts"]["d:piece"]["part_of"] == "d:whole"
    _, got = run(t, "trail", "t", "d:piece", "--why", "stuck", capsys=capsys)
    assert "wide first: t/d:whole has no overview recorded" in got.out
    run(t, "trail", "--back")
    run(t, "taught", "t", "d:whole", "--overview")
    assert L.load_state(cfg, "t")["concepts"]["d:whole"]["overviewed"] == "2030-03-20"
    _, got = run(t, "trail", "t", "d:piece", capsys=capsys)
    assert "wide first" not in got.out


def test_session_names_a_piece_in_play_whose_whole_has_no_overview(cfg, t, capsys):
    run(t, "taught", "t", "d:piece")
    _, got = run(t, "session", "t", capsys=capsys)
    assert "wide first: no overview recorded for d:whole" in got.out
    run(t, "taught", "t", "d:whole", "--overview")
    _, got = run(t, "session", "t", capsys=capsys)
    assert "wide first" not in got.out


def test_an_overview_is_a_teach_row_and_replays(cfg, t):
    run(t, "taught", "t", "d:whole", "--overview")
    row = L.read_log(cfg, "t")[0][-1]
    assert row["mode"] == "teach" and row["overview"] is True
    assert run(t, "rebuild", "t", "--check")[0] == 0
    with pytest.raises(ValueError):
        L._check_row({**row, "mode": "practice"})
