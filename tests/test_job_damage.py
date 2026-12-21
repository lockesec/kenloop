"""The job search says so when what it rests on moved, is lost or cannot be read (from a sweep that damaged
each of its files in turn)."""
import json
import shutil

import pytest

from kenloop.career import config as CC
from kenloop.career import demand as DM
from kenloop.career import jobs as J

from conftest import doctor, run

JD = "Requirements:\n- Python and CORS\n"


@pytest.fixture
def checked(home, tmp_path, capsys):
    (home / "facts.md").write_text("## Held\n- REST\n")
    (home / "resumes").mkdir(exist_ok=True)
    (home / "resumes" / "resume.md").write_text("I build REST services\n")
    jd = tmp_path / "jd.txt"
    jd.write_text(JD)
    assert run(home, "jobs", "intake", "--company", "Acme", "--role", "Engineer", "--jd", str(jd), capsys=capsys)[0] == 0
    slug = next(p.name for p in (home / "roles").iterdir())
    assert run(home, "jobs", "check", slug, capsys=capsys)[0] == 0
    return home, slug


def _stale(home, slug):
    cfg = CC.load(home)
    return J.coverage_stale(cfg, slug, J.load_coverage(cfg, slug))


def test_a_copied_or_moved_home_keeps_its_coverage_and_demand_fresh(checked, tmp_path, capsys):
    home, slug = checked
    assert run(home, "jobs", "upskill", capsys=capsys)[0] == 0
    there = tmp_path / "elsewhere" / "study"
    shutil.copytree(home, there)
    assert not _stale(home, slug) and not _stale(there, slug)
    assert DM.load(CC.load(there))[1] is False
    (there / "facts.md").write_text("## Held\n- REST\n- CORS\n")          # a real change still makes it stale
    assert _stale(there, slug) and DM.load(CC.load(there))[1] is True


def test_a_report_fingerprinted_with_full_paths_still_reads_fresh_in_place(checked):
    home, slug = checked
    cfg = CC.load(home)
    p = home / "roles" / slug / "coverage.json"
    cov = json.loads(p.read_text())
    cov["inputs"] = J.coverage_inputs(cfg, slug, home / cov["resume"], absolute=True)
    p.write_text(json.dumps(cov))
    assert not _stale(home, slug)


@pytest.mark.parametrize("break_it", [lambda p: p.unlink(), lambda p: p.write_text("\n")], ids=["missing", "empty"])
def test_upskill_with_no_facts_measures_nothing_and_writes_nothing(checked, capsys, break_it):
    home, _slug = checked
    break_it(home / "facts.md")
    code, out = run(home, "jobs", "upskill", capsys=capsys)
    assert code == 2 and "NOT EVALUABLE upskill: facts.md is missing or empty" in out.out
    assert not (home / "upskill.json").exists()


def test_doctor_names_a_checked_role_whose_posting_is_lost(checked, capsys):
    home, slug = checked
    assert "posting-lost" not in {i["kind"] for i in doctor(home, capsys)[1]["items"]}
    (home / "roles" / slug / "jd.txt").write_text("")
    items = doctor(home, capsys)[1]["items"]
    assert [i["role"] for i in items if i["kind"] == "posting-lost"] == [slug]


def test_org_says_which_role_file_it_could_not_read(checked, capsys):
    home, slug = checked
    for n in range(3):
        shutil.copytree(home / "roles" / slug, home / "roles" / f"acme-{n}")
    assert run(home, "jobs", "org", "Acme", capsys=capsys)[0] == 0
    (home / "roles" / "acme-0" / "meta.json").write_text("{bad")
    code, out = run(home, "jobs", "org", "Acme", capsys=capsys)
    assert code == 2 and "3 posting(s)" in out.out and "acme-0" in out.err
