"""Practice exam (certs): a draw across domains in proportion to their size."""
import json
import re

import pytest

from kenloop import certs, loop
from kenloop.core import learn as L
from kenloop.core.errors import NOT_EVALUABLE, NotEvaluable, UsageError

from conftest import run

SYLLABUS = """# Cert

## Concepts
- net :: Ports :: well-known port numbers
- net :: Protocols :: what runs over TCP and UDP
- net :: Subnets :: dividing an address range
- crypto :: Hashing :: one-way functions
- crypto :: History :: why ciphers broke :: scope:depth
"""


@pytest.fixture
def cert(cfg, home):
    L.plan(cfg, "cert")
    (home / "topics" / "cert" / "syllabus.md").write_text(SYLLABUS)
    L.sync(cfg, "cert", quiet=True)
    L.bank(cfg, "cert", "net:ports", "Which port does HTTPS use?", "443", "rfc")
    return home / "topics" / "cert"


def test_the_draw_follows_domain_size_and_leaves_depth_out(cfg, cert, capsys):
    assert certs.exam(cfg, "cert", n=8) == 0
    out = capsys.readouterr().out
    doms = re.findall(r"^\s+\d+\. \[(\w+)\]", out, re.M)
    assert len(doms) == 8 and doms.count("net") == 6 and doms.count("crypto") == 2   # 3:1 over 8
    assert "History" not in out and "1 depth-scope concept(s) left out" in out
    assert "Q: Which port does HTTPS use?" in out and "--mode exam" in out


def test_a_topic_with_no_exam_scope_is_not_evaluable(cfg, home, capsys):
    L.plan(cfg, "deep")
    (home / "topics" / "deep" / "syllabus.md").write_text("## Concepts\n- d :: X :: y :: scope:depth\n")
    L.sync(cfg, "deep", quiet=True)
    assert certs.exam(cfg, "deep") == NOT_EVALUABLE
    assert "no exam-scope concepts" in capsys.readouterr().out


def test_the_cli_runs_it(home, cert):
    assert run(home, "cert", "exam", "cert", "--n", "4")[0] == 0


def test_a_banked_question_is_never_printed_twice_in_one_exam(cfg, cert, capsys):
    """Four concepts and twenty draws: the one banked question is asked once; the other draws
    on that concept ask for a new question, so the pass mark is not computed over repeats."""
    assert certs.exam(cfg, "cert", n=20) == 0
    out = capsys.readouterr().out
    assert out.count("Q: Which port does HTTPS use?") == 1, out
    assert len(re.findall(r"^\s+\d+\. \[", out, re.M)) == 20


# --- the draw by exam weight -----------------------------------------------------------------------

PATH = """## Path

1. **net** — networks :: intent:pass :: weight:{net}
2. **crypto** — ciphers{crypto}

"""


def _weigh(cert, net, crypto=""):
    p = cert / "syllabus.md"
    p.write_text(SYLLABUS.replace("## Concepts", PATH.format(net=net, crypto=crypto) + "## Concepts"))


def _domains(cfg, capsys, n):
    capsys.readouterr()
    assert certs.exam(cfg, "cert", n=n) == 0
    out = capsys.readouterr().out
    doms = re.findall(r"^\s+\d+\. \[(\w+)\]", out, re.M)
    return doms.count("net"), doms.count("crypto"), out


def test_exam_weights_replace_domain_size_in_the_draw(cfg, cert, capsys):
    _weigh(cert, 25, " :: weight:75")
    net, crypto, out = _domains(cfg, capsys, 8)
    assert (net, crypto) == (2, 6) and "drawn by the exam weights" in out      # by size it is 6 and 2


@pytest.mark.parametrize("marker", ["", " :: weight:0"])
def test_a_rung_with_no_weight_or_zero_is_left_out_and_said(cfg, cert, capsys, marker):
    _weigh(cert, 100, marker)
    net, crypto, out = _domains(cfg, capsys, 8)
    assert (net, crypto) == (8, 0) and "1 concept(s) on rungs with no exam weight left out" in out


def test_a_weighted_rung_with_no_concept_is_named_with_its_share(cfg, cert, capsys):
    _weigh(cert, 30, " :: weight:20\n3. **ops** — not written yet :: weight:50")
    out = _domains(cfg, capsys, 8)[2]
    assert "NOT COVERED: 50% of the exam by weight" in out and "(ops)" in out
    _weigh(cert, 30, " :: weight:70")
    assert "NOT COVERED" not in _domains(cfg, capsys, 8)[2]


def test_a_weight_that_is_not_a_number_is_refused(cfg, cert):
    _weigh(cert, "lots")
    with pytest.raises(UsageError, match="weight 'lots'"):
        certs.exam(cfg, "cert")


def test_weights_on_empty_rungs_only_are_not_evaluable(cfg, cert):
    _weigh(cert, 0)
    with pytest.raises(NotEvaluable, match="no rung with an exam weight"):
        certs.exam(cfg, "cert")


# --- the date and the practice exam in `next` and `doctor` --------------------------------------------

def _rule(cfg, name):
    return next(e for e in loop.evaluate(cfg) if e["rule"] == name)


def _date(cert, day):
    conf = json.loads((cert / "topic.json").read_text())
    (cert / "topic.json").write_text(json.dumps({**conf, "deadline": day}))


@pytest.mark.parametrize("day,past", [("2030-03-19", True), ("2030-03-20", False), ("2030-03-21", False)])
def test_a_past_exam_date_is_asked_about_not_counted_from(cfg, home, cert, capsys, day, past):
    _date(cert, day)                                          # today is 2030-03-20
    assert (_rule(cfg, "exam-date")["status"] == "fired") is past
    assert any("has passed" in t for _l, t in certs.doctor(cfg)) is past
    capsys.readouterr()
    certs.show_exam(cfg, "cert")
    out = capsys.readouterr().out
    assert ("has passed" in out) is past and ("days)" in out) is not past


def test_a_passed_topic_keeps_its_old_exam_date_quietly(cfg, cert):
    _date(cert, "2030-03-19")
    conf = json.loads((cert / "topic.json").read_text())
    (cert / "topic.json").write_text(json.dumps({**conf, "complete": "2030-03-19"}))
    assert _rule(cfg, "exam-date")["status"] == "not fired" and certs.doctor(cfg) == []


def _pass_topic(cert):
    conf = json.loads((cert / "topic.json").read_text())
    (cert / "topic.json").write_text(json.dumps({**conf, "intent": "pass"}))


def test_a_half_studied_pass_topic_is_offered_a_practice_exam_before_its_reviews(cfg, cert, monkeypatch):
    L.taught(cfg, "cert", "net:ports", quiet=True)
    L.taught(cfg, "cert", "net:protocols", quiet=True)        # 2 of 4 exam concepts
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-25")
    assert _rule(cfg, "practice")["status"] == "not fired"    # not set to pass
    _pass_topic(cert)
    e = _rule(cfg, "practice")
    assert e["status"] == "fired" and e["argv"][1:] == ["cert", "exam", "cert"]
    assert "2 of 4" in e["reason"] and "no exam date set" in e["reason"]
    assert next(x for x in loop.evaluate(cfg) if x["status"] == "fired")["rule"] == "practice"
    L.record(cfg, "cert", "net:ports", "ok", mode="exam", quiet=True)
    assert _rule(cfg, "practice")["status"] == "not fired"
    monkeypatch.setenv("KENLOOP_TODAY", "2030-04-07")         # 13 days on
    assert _rule(cfg, "practice")["status"] == "not fired"
    monkeypatch.setenv("KENLOOP_TODAY", "2030-04-08")         # 14
    assert _rule(cfg, "practice")["status"] == "fired"


def test_too_little_studied_or_no_bank_offers_no_practice_exam(cfg, cert):
    _pass_topic(cert)
    L.taught(cfg, "cert", "net:ports", quiet=True)            # 1 of 4
    assert _rule(cfg, "practice")["status"] == "not fired"
    L.taught(cfg, "cert", "net:protocols", quiet=True)
    (cert / "questions.md").write_text("")
    assert _rule(cfg, "practice")["status"] == "not fired"
