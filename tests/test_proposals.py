"""A proposed start, its evidence and the learner's
verdict are rows, so the tutor's read of the learner is measured, not kept as prose."""
import pytest

from kenloop import proposals as PR
from kenloop.core import learn as L

from conftest import run


@pytest.fixture
def t(cfg, home):
    for slug in ("math", "gd"):
        L.plan(cfg, slug)
        (home / "topics" / slug / "syllabus.md").write_text("## Concepts\n- d :: signed numbers :: x\n- d :: slopes :: y\n")
        L.sync(cfg, slug, quiet=True)
    return home


def test_a_proposal_and_its_correction_are_kept_and_counted(cfg, t, capsys):
    assert run(t, "propose", "math", "1", "--why", "did fractions fine in money terms")[0] == 0
    assert run(t, "propose", "math", "--verdict", "corrected", "--chose", "0", "--said", "start at the bottom")[0] == 0
    run(t, "propose", "gd", "d:slopes", "--why", "asked about rise over run")
    run(t, "propose", "gd", "--verdict", "agree")
    decided, agreed, damaged = PR.record(cfg)
    assert (len(decided), agreed, damaged) == (2, 1, [])
    capsys.readouterr()
    code, got = run(t, "proposals", capsys=capsys)
    assert "corrected -> rung 0" in got.out and "agreed 1 of 2 decided" in got.out


def test_session_shows_the_record_before_the_tutor_proposes_again(cfg, t, capsys):
    run(t, "propose", "math", "1", "--why", "w")
    run(t, "propose", "math", "--verdict", "corrected", "--chose", "0")
    run(t, "propose", "gd", "d:slopes", "--why", "w")
    _, got = run(t, "session", "gd", capsys=capsys)
    assert "proposed starts (all topics): 0 of 1 agreed" in got.out
    assert "last corrected: proposed math rung 1, they chose rung 0" in got.out
    assert "open here: d:slopes" in got.out


def test_no_proposals_print_nothing_and_undecided_reads_unmeasured(cfg, t, capsys):
    _, got = run(t, "session", "gd", capsys=capsys)
    assert "proposed starts" not in got.out
    run(t, "propose", "gd", "0", "--why", "w")
    _, got = run(t, "proposals", capsys=capsys)
    assert "UNMEASURED" in got.out


@pytest.mark.parametrize("argv", [["propose", "gd", "1"], ["propose", "gd", "--verdict", "agree"],
                                  ["propose", "gd", "1", "--why", "w", "--chose", "0"],
                                  ["propose", "gd", "d:nope", "--why", "w"]])
def test_bad_calls_are_usage_errors(t, argv):
    assert run(t, *argv)[0] == 64


def test_a_corrected_verdict_must_say_what_they_chose(cfg, t):
    run(t, "propose", "gd", "1", "--why", "w")
    assert run(t, "propose", "gd", "--verdict", "corrected")[0] == 64
    assert PR.record(cfg)[0] == []


def test_a_damaged_line_is_reported_never_read_as_no_record(cfg, t, capsys):
    run(t, "propose", "gd", "1", "--why", "w")
    with open(t / "proposals.jsonl", "a") as f:
        f.write('{"date": "x"}\n')
    code, got = run(t, "proposals", capsys=capsys)
    assert code == 2 and "proposals.jsonl is damaged" in got.err
    assert "NOT EVALUABLE" in PR.summary_line(cfg, "gd")
    code, got = run(t, "session", "gd", capsys=capsys)
    assert "proposed starts: NOT EVALUABLE" in got.out
    code, got = run(t, "doctor", capsys=capsys)
    assert code != 0 and "proposals.jsonl" in got.out
