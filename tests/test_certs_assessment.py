"""Outside assessments: a vendor practice test is the second rater for the record."""
import json

import pytest

from kenloop import certs
from kenloop.core import learn as L
from kenloop.core.errors import NOT_EVALUABLE, UsageError

from conftest import at, make_topic, run

SYLLABUS = """# Cert

## Concepts
- net :: Ports :: well-known port numbers
- net :: Protocols :: what runs over TCP and UDP
- crypto :: Hashing :: one-way functions
- crypto :: History :: why ciphers broke :: scope:depth
- cloud :: Regions :: where it runs
"""


@pytest.fixture
def cert(cfg, home):
    L.plan(cfg, "cert")
    (home / "topics" / "cert" / "syllabus.md").write_text(SYLLABUS)
    L.sync(cfg, "cert", quiet=True)
    return home / "topics" / "cert"


def _line(out, area):
    return next(x for x in out.splitlines() if x.strip().startswith(area))


def test_record_then_show_names_agreement_disagreement_and_absence(cfg, cert, capsys, monkeypatch):
    for day, r in zip(("2030-01-01", "2030-01-02", "2030-01-03"), ("ok", "ok", "partial")):
        monkeypatch.setenv("KENLOOP_TODAY", day)        # one fresh answer a day: a same-day repeat is not
        L.record(cfg, "cert", "net:ports", "miss", quiet=True)          # record says net is 0%
        L.record(cfg, "cert", "crypto:hashing", r, quiet=True)
    capsys.readouterr()
    assert certs.record_assessment(cfg, "cert", "Vendor practice", ["net=90", "crypto=70", "cloud=40"],
                                   overall=66) == 0
    out = capsys.readouterr().out
    assert "overall 66%" in out
    assert "DISAGREE: outside higher" in _line(out, "net")               # 90 vs 0
    assert "agree" in _line(out, "crypto") and "DISAGREE" not in _line(out, "crypto")
    assert "UNMEASURED by the record" in _line(out, "cloud")              # never read as 0% weak
    row = json.loads((cert / "assessments.jsonl").read_text().splitlines()[0])
    assert row["areas"][0] == {"domains": ["net"], "score": 90} and row["source"] == "Vendor practice"


def test_it_never_moves_credit(cfg, cert):
    before = L.load_state(cfg, "cert")["concepts"]
    certs.record_assessment(cfg, "cert", "Vendor", ["net,crypto=100"])
    assert L.load_state(cfg, "cert")["concepts"] == before


@pytest.mark.parametrize("area, why", [
    ("net", "DOMAIN=PERCENT"), ("net=abc", "not a whole percent"), ("net=101", "not 0-100"),
    ("nope=50", "no such domain"), ("=50", "DOMAIN=PERCENT"),
])
def test_a_bad_area_is_a_usage_error_naming_the_fix(cfg, cert, area, why):
    with pytest.raises(UsageError, match=why):
        certs.record_assessment(cfg, "cert", "Vendor", [area])
    assert not (cert / "assessments.jsonl").exists()


def test_a_depth_domain_is_not_an_assessment_area(cfg, home):
    L.plan(cfg, "d")
    (home / "topics" / "d" / "syllabus.md").write_text("# D\n\n## Concepts\n- deep :: X :: y :: scope:depth\n"
                                                         "- exam :: Z :: w\n")
    L.sync(cfg, "d", quiet=True)
    with pytest.raises(UsageError, match="no such domain deep"):
        certs.record_assessment(cfg, "d", "Vendor", ["deep=50"])


def test_source_without_area_is_refused_and_nothing_shown_says_how(cfg, home, cert, capsys):
    with pytest.raises(UsageError, match="--source and at least one --area"):
        certs.record_assessment(cfg, "cert", "Vendor", [])
    assert certs.show_assessments(cfg, "cert") == 0
    assert "no outside assessment recorded" in capsys.readouterr().out


def test_the_cli_records_and_shows(home, cert, capsys):
    code, _ = run(home, "cert", "assessment", "cert", "--source", "MS PA", "--area", "net=80%",
                  "--area", "cloud=50", "--on", "2026-01-02", capsys=capsys)
    assert code == 0
    code, out = run(home, "cert", "assessment", "cert", capsys=capsys)
    assert code == 0 and "MS PA on 2026-01-02" in out.out and "80%" in out.out


def test_a_damaged_row_reads_not_evaluable(cfg, cert, capsys):
    (cert / "assessments.jsonl").write_text('{"date": "x"}\n')
    assert certs.show_assessments(cfg, "cert") == NOT_EVALUABLE


def test_a_note_is_kept_and_shown(home, cert, capsys):
    code, _ = run(home, "cert", "assessment", "cert", "--source", "MS PA", "--area", "net=67",
                  "--note", "several answers guessed from context", capsys=capsys)
    assert code == 0
    code, out = run(home, "cert", "assessment", "cert", capsys=capsys)
    assert "note: several answers guessed from context" in out.out
    assert '"note": "several answers guessed from context"' in (cert / "assessments.jsonl").read_text()


def test_a_long_area_never_runs_into_its_score(cfg, cert, capsys):
    certs.record_assessment(cfg, "cert", "Vendor", ["net,crypto,cloud,net,crypto,cloud,net,crypto=60"])
    line = next(x for x in capsys.readouterr().out.splitlines() if "60%" in x)
    assert " 60%" in line


# --- an area list written with commas ----------------------------------------------------------------

def test_an_area_list_written_with_commas_gets_the_right_form(cfg, home, capsys):
    """'--area a=90,b=85' said 'no such domain a=90'."""
    make_topic(cfg, home, "c", ["a :: x :: y", "b :: z :: y"], outlets=("career",))
    code, out = run(home, "cert", "assessment", "c", "--source", "s", "--area", "a=90,b=85", capsys=capsys)
    assert code == 64 and "one --area per vendor area" in out.err and "no such domain" not in out.err


# --- what the assessment record counts and refuses ---------------------------------------------------

def test_cert_assessment_orphan_flags_are_refused(cfg, home, capsys):
    make_topic(cfg, home, "net", ["a :: one :: x"])
    code, out = run(home, "cert", "assessment", "net", "--overall", "80", capsys=capsys)
    assert code == 64 and "--source" in out.err


def test_the_assessment_record_counts_only_exam_like_answers(cfg, home, monkeypatch, capsys):
    """The record's percent counted same-day repeats, hinted answers and read-throughs as right:
    three misses, each followed by a right repeat the same day, read 50% where an exam reads 0%."""
    from kenloop import certs
    make_topic(cfg, home, "c", ["net :: Ports :: numbers"])
    for d in ("2030-01-01", "2030-01-02", "2030-01-03"):
        at(monkeypatch, d)
        L.record(cfg, "c", "net:ports", "miss", quiet=True)
        L.record(cfg, "c", "net:ports", "ok", quiet=True)               # a repeat: seen today
    at(monkeypatch, "2030-01-04")
    L.record(cfg, "c", "net:ports", "ok", hint_depth=2, quiet=True)     # hinted: not exam-like
    L.record(cfg, "c", "net:ports", "ok", mode="learn", quiet=True)     # a read-through
    capsys.readouterr()
    certs.record_assessment(cfg, "c", "Vendor", ["net=0"])
    line = next(x for x in capsys.readouterr().out.splitlines() if x.strip().startswith("net"))
    assert "0% of 3" in line and "agree" in line


def test_the_assessment_counts_a_right_guess_as_right_as_the_exam_would(cfg, home, monkeypatch, capsys):
    """The outside exam scores a right guess; the record's column does too
    (credit elsewhere still treats a guess as no credit)."""
    from kenloop import certs
    make_topic(cfg, home, "c", ["net :: Ports :: numbers"])
    for d in ("2030-01-01", "2030-01-02", "2030-01-03"):
        at(monkeypatch, d)
        L.record(cfg, "c", "net:ports", "ok", guess=True, quiet=True)
    capsys.readouterr()
    certs.record_assessment(cfg, "c", "Vendor", ["net=100"])
    assert "100% of 3" in capsys.readouterr().out

