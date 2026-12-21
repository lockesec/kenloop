"""What doctor reports: it names the same findings check-claims would, is never clean on
nothing, and says what it checked."""
import json
import os
from pathlib import Path
import stat

import pytest

from kenloop import cli, loop
from kenloop.career import facts as F
from kenloop.career import jobs as J
from kenloop.career import config as CC
from kenloop.core import learn as L

from conftest import basic_topic, doc_section, doctor, item, kinds, make_topic, run


def _cfg(tmp_path, facts_text, resume="REST and Docker\n", toml='[ats]\npacks = ["web"]\n'):
    from conftest import WEB
    h = tmp_path / "h"
    assert cli.main(["--home", str(h), "init"]) == 0
    (h / "lexicons" / "web.toml").write_text(WEB)
    (h / "config.toml").write_text(toml)
    (h / "facts.md").write_text(facts_text, encoding="utf-8")
    (h / "resumes" / "resume.md").write_text(resume)
    return CC.load(h), h


def _cfg_2(tmp_path, facts_text, resume="REST and Docker\n"):
    from conftest import WEB
    h = tmp_path / "h"
    assert cli.main(["--home", str(h), "init"]) == 0
    (h / "lexicons" / "web.toml").write_text(WEB)
    (h / "config.toml").write_text('[ats]\npacks = ["web"]\n')
    (h / "facts.md").write_text(facts_text, encoding="utf-8")
    (h / "resumes" / "resume.md").write_text(resume, encoding="utf-8")
    return CC.load(h), h


LEX = """name = "web"
[categories]
protocols = ["http", "tls", "dns", "tcp", "ci/cd"]
api = ["rest", "json", "graphql"]
ops = ["cdn", "docker", "redis", "iso", "services"]
data = ["sql", "postgresql", "r"]
lang = ["go", "kubernetes"]
"""


def _cfg_3(tmp_path, facts_text="## Held\n- REST\n", resume="REST\n"):
    h = tmp_path / "h"
    assert cli.main(["--home", str(h), "init"]) == 0
    (h / "lexicons" / "web.toml").write_text(LEX)
    (h / "config.toml").write_text('[ats]\npacks = ["web"]\n')
    (h / "facts.md").write_text(facts_text, encoding="utf-8")
    (h / "resumes" / "resume.md").write_text(resume, encoding="utf-8")
    return CC.load(h), h


LEX_2 = """name = "web"
[categories]
protocols = ["http", "tls", "dns", "tcp", "ci/cd"]
api = ["rest", "json", "graphql"]
ops = ["cdn", "docker", "redis", "iso", "services", "bash", "mongodb", "hbase"]
data = ["sql", "postgresql", "r"]
lang = ["go", "kubernetes", "python"]
"""


def _cfg_4(tmp_path, facts_text="## Held\n- REST\n", resume="REST\n"):
    h = tmp_path / "h"
    assert cli.main(["--home", str(h), "init"]) == 0
    (h / "lexicons" / "web.toml").write_text(LEX_2)
    (h / "config.toml").write_text('[ats]\npacks = ["web"]\n')
    (h / "facts.md").write_text(facts_text, encoding="utf-8")
    (h / "resumes" / "resume.md").write_bytes(resume if isinstance(resume, bytes) else resume.encode("utf-8"))
    return CC.load(h), h


def _doctor_home(tmp_path, capsys, facts, resume, jd="REST and Docker"):
    cfg, h = _cfg_4(tmp_path, facts, resume)
    slug, _ = J.intake(cfg, "acme", "dev", jd=jd)
    J.check(cfg, slug)
    capsys.readouterr()
    return cfg, h


LEX_3 = """name = "web"
[categories]
protocols = ["http", "tls", "dns", "tcp", "ci/cd"]
api = ["rest", "json", "graphql"]
ops = ["cdn", "docker", "redis", "iso", "services", "bash", "mongodb", "hbase", "firewalls", "aws"]
data = ["sql", "postgresql", "r"]
lang = ["go", "kubernetes", "python"]
"""


def _cfg_5(tmp_path, facts_text="## Held\n- REST\n", resume="REST\n"):
    h = tmp_path / "h"
    assert cli.main(["--home", str(h), "init"]) == 0
    (h / "lexicons" / "web.toml").write_text(LEX_3)
    (h / "config.toml").write_text('[ats]\npacks = ["web"]\n')
    (h / "facts.md").write_text(facts_text, encoding="utf-8")
    (h / "resumes" / "resume.md").write_bytes(resume if isinstance(resume, bytes) else resume.encode("utf-8"))
    return CC.load(h), h


def _mk(tmp_path, facts="## Held\n- REST\n"):
    cfg, h = _cfg_5(tmp_path, facts, "REST and SQL\n")
    jd = tmp_path / "jd.txt"
    jd.write_text("We need REST, Docker and SQL")
    assert cli.main(["--home", str(h), "jobs", "intake", "--company", "acme", "--role", "dev",
                     "--jd", str(jd)]) == 0
    assert cli.main(["--home", str(h), "plan", "t1"]) == 0
    return h


ROOT = Path(__file__).resolve().parents[1]


# --- Doctor reports what check-claims would -------------------------------------------------------

def test_doctor_finding_names_line_and_cause(tmp_path, capsys):
    cfg, h = _cfg(tmp_path, "## Held\n- Python\n- Docker (learning)\n")
    found = item(loop.doctor_data(cfg), "facts-qualified")
    assert found["level"] == "FINDING" and found["line"] == 3 and "learning" in found["text"]


def test_unclosed_comment_after_held_is_a_doctor_finding(tmp_path, capsys):
    cfg, h = _cfg(tmp_path, "## Held\n- Go\n<!-- oops\n- Rust\n")
    assert F.holds("go", cfg.facts.read_text()) and not F.holds("rust", cfg.facts.read_text())
    found = item(loop.doctor_data(cfg), "facts-unclosed")
    assert found["level"] == "FINDING" and found["line"] == 3


def test_doctor_reports_closed_construct_hiding_a_held_line(tmp_path, capsys):
    cfg, _h = _cfg_2(tmp_path, "## Held\n- REST\n<!--\n- Docker\n-->\n")
    capsys.readouterr()
    d = loop.doctor_data(cfg)
    assert d["code"] == 1 and item(d, "facts-hidden-item")["line"] == 4


def test_doctor_ignores_an_ordinary_comment(tmp_path, capsys):
    cfg, _h = _cfg_2(tmp_path, "## Held\n<!-- keep sorted -->\n- REST\n")
    capsys.readouterr()
    assert not {"facts-hidden-item", "facts-hidden-qualifier"} & kinds(loop.doctor_data(cfg))


def test_doctor_does_not_say_clean_when_the_resume_is_disguised(tmp_path, capsys):
    cfg, _h = _cfg_3(tmp_path, resume="REST and Dockеr\n")
    slug, _ = J.intake(cfg, "acme", "dev", jd="We need REST")
    J.check(cfg, slug)
    capsys.readouterr()
    d = loop.doctor_data(cfg)
    assert d["verdict"] == "FINDINGS" and item(d, "resume-claim")["claim"] == "suspicious-characters"


def test_doctor_stays_clean_for_a_plain_resume(tmp_path, capsys):
    cfg, _h = _cfg_3(tmp_path, resume="REST in São Paulo\n")
    slug, _ = J.intake(cfg, "acme", "dev", jd="We need REST")
    J.check(cfg, slug)
    capsys.readouterr()
    assert loop.doctor_data(cfg)["verdict"] == "CLEAN"


def test_held_line_spelled_with_a_look_alike_is_a_doctor_finding(tmp_path, capsys):
    cfg, h = _doctor_home(tmp_path, capsys, "## Held\n- REST\n- Dockеr\n", "REST Docker\n")
    assert J.check_claims(cfg, "resumes/resume.md") == 1
    capsys.readouterr()
    rc, d = doctor(h, capsys)
    assert rc == 1 and item(d, "resume-claim")["claim"] == "contradiction", d


def test_resume_stating_an_unheld_term_is_a_doctor_finding(tmp_path, capsys):
    cfg, h = _doctor_home(tmp_path, capsys, "## Learning\n- Docker\n## Held\n- REST\n", "REST Docker\n")
    assert J.check_claims(cfg, "resumes/resume.md") == 1
    capsys.readouterr()
    rc, d = doctor(h, capsys)
    found = item(d, "resume-claim")
    assert rc == 1 and found["claim"] == "not held" and found["term"].lower() == "docker", d


def test_quiet_direction_a_resume_of_held_terms_is_clean(tmp_path, capsys):
    cfg, h = _doctor_home(tmp_path, capsys, "## Held\n- REST\n- Docker\n", "REST Docker\n")
    assert J.check_claims(cfg, "resumes/resume.md") == 0
    capsys.readouterr()
    rc, d = doctor(h, capsys)
    assert rc == 0 and d["verdict"] == "CLEAN", d


def test_doctor_scans_the_resume_a_role_names(tmp_path, capsys):
    cfg, h = _doctor_home(tmp_path, capsys, "## Held\n- REST\n", "REST\n")
    (h / "resumes" / "other.md").write_text("REST Docker\n")
    meta = json.loads((h / "roles" / "acme-dev" / "meta.json").read_text())
    meta["resume"] = "resumes/other.md"
    (h / "roles" / "acme-dev" / "meta.json").write_text(json.dumps(meta))
    rc, d = doctor(h, capsys)
    assert rc != 0 and item(d, "resume-claim")["resume"] == "other.md"


# --- Doctor reports absence and damage ------------------------------------------------------------

@pytest.mark.parametrize("how", ["empty", "missing"])
def test_doctor_with_empty_or_missing_facts_is_not_evaluable(home, capsys, how):
    assert run(home, "plan", "t1")[0] == 0
    if how == "empty":
        (home / "facts.md").write_text("")
    else:
        (home / "facts.md").unlink()
    capsys.readouterr()
    rc, d = doctor(home, capsys)
    assert rc == 2 and item(d, "facts")["level"] == "NOT EVALUABLE", d


def test_doctor_with_facts_still_clean(home, capsys):
    assert run(home, "plan", "t1")[0] == 0
    capsys.readouterr()
    rc, d = doctor(home, capsys)
    assert rc == 0 and d["verdict"] == "CLEAN"


def test_doctor_names_a_missing_resume_and_exits_2(tmp_path, capsys):
    h = _mk(tmp_path, "## Held\n- REST\n- SQL\n")
    assert cli.main(["--home", str(h), "jobs", "check", "acme-dev"]) == 0
    (h / "resumes" / "resume.md").unlink()
    capsys.readouterr()
    rc, d = doctor(h, capsys)
    assert rc == 2 and item(d, "resume-missing")["role"] == "acme-dev", d


def test_quiet_direction_doctor_with_the_resume_present_is_clean(tmp_path, capsys):
    h = _mk(tmp_path, "## Held\n- REST\n- SQL\n- Docker\n")
    assert cli.main(["--home", str(h), "jobs", "check", "acme-dev"]) == 0
    capsys.readouterr()
    rc, d = doctor(h, capsys)
    assert "resume-missing" not in kinds(d) and rc == 0, d


def test_doctor_does_not_say_no_roles_when_a_role_has_no_posting(tmp_path, capsys):
    cfg, h = _cfg_5(tmp_path)
    assert cli.main(["--home", str(h), "jobs", "intake", "--company", "a", "--role", "b"]) == 0
    capsys.readouterr()
    rc, d = doctor(h, capsys)
    assert rc == 2 and "1 role(s), none with a posting" in item(d, "empty-home")["text"], d


def test_doctor_on_a_fresh_empty_home_is_not_evaluable(home, capsys):
    code, d = doctor(home, capsys)
    assert code == 2 and kinds(d) == {"empty-home"} and d["checked"] is None
    assert "0 topic(s), 0 role(s)" in d["items"][0]["text"]


def test_a_clean_doctor_prints_what_it_checked(home, capsys):
    J.intake(__import__("kenloop.career.config", fromlist=["x"]).load(home), "Acme", "Dev", jd="REST")
    (home / "facts.md").write_text("## Held\n- REST\n")      # doctor also gates the resume's claims
    (home / "resumes" / "resume.md").write_text("REST")
    assert run(home, "jobs", "check", "acme-dev", capsys=capsys)[0] == 0
    code, d = doctor(home, capsys)
    assert code == 0 and d["checked"] == {"roles": 1, "topics": 0} and d["verdict"] == "CLEAN"


def test_demo_doctor_has_no_duplicate_stale_warning(tmp_path):
    import subprocess
    import sys
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    shim = tmp_path / "bin"
    shim.mkdir()
    (shim / "ken").write_text(f"#!/bin/sh\nexec {sys.executable} -m kenloop \"$@\"\n")
    (shim / "ken").chmod(0o755)
    env["PATH"] = f"{shim}:{env['PATH']}"
    r = subprocess.run(["sh", str(ROOT / "examples" / "demo.sh")], env=env, capture_output=True, text=True)
    assert r.returncode == 0
    assert "stale" not in r.stderr, r.stderr


def _broken_career(home):
    with open(home / "config.toml", "a") as f:
        f.write('\n[wants]\nfamilies = "notalist"\n')


@pytest.mark.parametrize("argv", [("due",), ("next",), ("record", "t1", "net:alpha", "ok")])
def test_a_broken_career_section_does_not_stop_a_study_verb(home, capsys, argv):
    """A bad [wants]/[digest]/... section stopped `ken due`, `quiz` and
    `record` with exit 2. Only the job search stops now; a study verb runs and says why."""
    assert run(home, "plan", "t1", "--goal", "g")[0] == 0
    (home / "topics" / "t1" / "syllabus.md").write_text("## Concepts\n- net :: Alpha :: a\n")
    assert run(home, "sync", "t1")[0] in (0, 1)
    _broken_career(home)
    code, out = run(home, *argv, capsys=capsys)
    assert code == 0 and "unknown [wants] key" in out.err and "job-search sections are not read" in out.err


def test_a_broken_career_section_still_stops_the_job_search_and_doctor_names_it(home, capsys):
    _broken_career(home)
    code, out = run(home, "jobs", "board", capsys=capsys)
    assert code == 2 and "unknown [wants] key" in out.err
    code, d = doctor(home, capsys)
    found = item(d, "career-config")
    assert code == 2 and found["level"] == "NOT EVALUABLE" and "unknown [wants] key" in found["text"]
    code, out = run(home, "next", "--all", capsys=capsys)
    assert all(f"{r:<11} off" in out.out for r in loop.JOB_RULES)


def test_a_toml_syntax_error_still_stops_every_verb(home, capsys):
    (home / "config.toml").write_text("[ats\n")
    assert run(home, "due", capsys=capsys)[0] == 2


# --- a bad syllabus marker; a qualifier hidden in a comment ------------------------------------------

def _bad_marker(home):
    p = home / "topics" / "t" / "syllabus.md"
    p.write_text(p.read_text() + "- d :: broken :: scope:bogus\n")


def test_a_bad_syllabus_marker_is_reported_for_its_topic_and_doctor_finishes(home, capsys):
    basic_topic(home)
    _bad_marker(home)
    code, d = doctor(home, capsys)
    found = item(d, "topic")
    assert code == 2 and found["topic"] == "t" and "unknown scope" in found["text"]


def test_a_bad_syllabus_marker_does_not_abort_next(home, capsys):
    basic_topic(home)
    _bad_marker(home)
    cli.main(["--home", str(home), "next"])
    assert "unknown scope" in capsys.readouterr().out


def test_doctor_flags_a_qualifier_hidden_in_a_comment(home, capsys):
    (home / "facts.md").write_text("## Held\n- Docker <!-- not yet, learning -->\n")
    code, d = doctor(home, capsys)
    assert code != 0 and item(d, "facts-hidden-qualifier")["line"] == 2


def test_doctor_does_not_flag_a_plain_comment(home, capsys):
    (home / "facts.md").write_text("## Held\n- Docker <!-- from the 2024 job -->\n")
    assert "facts-hidden-qualifier" not in kinds(doctor(home, capsys)[1])


# --- a read-only home; a study-only home; history whose line is gone ---------------------------------

@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="needs a non-root POSIX user")
def test_doctor_names_a_read_only_home(cfg, home, capsys):
    """Doctor CLEAN on a home where record failed with PermissionError."""
    make_topic(cfg, home, "t", ["d :: c :: x"])
    mode = home.stat().st_mode
    home.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        code, d = doctor(home, capsys)
    finally:
        home.chmod(mode)
    assert code == 2 and "home-read-only" in kinds(d)


def test_doctor_does_not_send_a_study_only_home_to_the_job_search(cfg, home, capsys):
    """'no upskill.json yet: run ken jobs upskill' on every run."""
    make_topic(cfg, home, "t", ["d :: c :: x"])
    code, out = run(home, "doctor", "--json", capsys=capsys)
    assert "upskill" not in out.err and json.loads(out.out)["checked"] == {"roles": None, "topics": 1}


def test_doctor_flags_history_whose_syllabus_line_is_gone(cfg, home, monkeypatch, capsys):
    """A hand-renamed syllabus line orphaned a concept's history; doctor said CLEAN."""
    make_topic(cfg, home, "t", ["d :: c :: x"])
    L.record(cfg, "t", "d:c", "ok", quiet=True)
    (home / "topics" / "t" / "syllabus.md").write_text("## Concepts\n- d :: c renamed :: x\n")
    L.sync(cfg, "t", quiet=True)
    code, d = doctor(home, capsys)
    found = item(d, "history-unread")
    assert code >= 1 and found["topic"] == "t" and found["text"].startswith("t/d:c: has a history")


# --- a damaged strict ledger does not stop doctor half way -------------------------------------------

def test_a_damaged_strict_ledger_does_not_stop_doctor_half_way(cfg, home, capsys):
    """A damaged focus.jsonl (strict) raised out of the doctor seam: doctor stopped mid-way and
    the checks after it never ran."""
    make_topic(cfg, home, "net", ["a :: one :: x"])
    (home / "focus.jsonl").write_text("{broken\n")
    code, d = doctor(home, capsys)
    assert code == 2
    assert any(i["level"] == "NOT EVALUABLE" and "focus" in i["text"] for i in d["items"])
    assert d["checked"] is not None       # doctor ran to the end



# --- the JSON report is documented -------------------------------------------------------------------

def test_every_doctor_kind_and_field_is_documented():
    """The kinds and fields are declared (doctor refuses an item outside them, so every doctor test
    run checks what it emits); the doc must name each declared one. This read the function's source
    with a regex before, which a kind passed in a variable would have slipped past."""
    import re
    section = doc_section("doctor --json")
    named = set(re.findall(r"[a-z]+(?:-[a-z]+)*", section))
    assert loop.DOCTOR_KINDS <= named, sorted(loop.DOCTOR_KINDS - named)
    fields = loop.DOCTOR_FIELDS | {"level", "kind", "text", "items", "checked", "verdict", "code"}
    assert fields <= set(re.findall(r"`(\w+)`", section)), sorted(fields - set(re.findall(r"`(\w+)`", section)))


def test_doctor_refuses_an_item_outside_its_declared_kinds(home, monkeypatch):
    monkeypatch.setattr(loop, "DOCTOR_KINDS", loop.DOCTOR_KINDS - {"empty-home"})
    with pytest.raises(ValueError, match="empty-home"):
        loop.doctor_data(__import__("kenloop.career.config", fromlist=["x"]).load(home))


def test_an_unreadable_format_stamp_is_not_evaluable(home, capsys):
    """A .ken-format holding no number was only a stderr warning: doctor exited 0."""
    basic_topic(home)
    (home / ".ken-format").write_text("garbage\n")
    code, items = doctor(home, capsys)
    assert code == 2 and "format-unreadable" in kinds(items)
    assert (home / ".ken-format").read_text() == "garbage\n"        # never overwritten


def test_a_damaged_demand_file_is_not_evaluable_but_an_absent_one_is_not_damage(home, capsys):
    """A damaged upskill.json was only a warning, though `jobs gaps` and next's seed rule cannot run."""
    J.intake(__import__("kenloop.career.config", fromlist=["x"]).load(home), "Acme", "Dev", jd="REST")
    code, items = doctor(home, capsys)
    assert "upskill" not in kinds(items)
    (home / "upskill.json").write_text('{"schema": 2, "buckets": "nope"}')
    code, items = doctor(home, capsys)
    assert code == 2 and "upskill" in kinds(items)
