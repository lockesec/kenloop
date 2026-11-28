"""The suggested fit counts what a posting asks, not the words it happens to use (XB-CC-310.l).

Found tailoring two real postings (2026-11-27): GitLab SIRT suggested 3.0 because "GCP and/or AWS"
counted as two required skills and 5 of 9 requirement lines were silently unscored; GuidePoint AI
suggested 1.5 because "Preferred Experience and Education" was not read as a heading, so every
preferred line counted as required, and "GuidePoint" itself was a missing skill."""
import json

from kenloop import cli
from kenloop.career import config as CC
from kenloop.career import jobs as J


def setup(home, posting, held, company="Acme", role="SOC"):
    (home / "config.toml").write_text('[profile]\nresume = "resumes/resume.md"\nyears = "3"\n'
                                      '[ats]\npacks = ["security"]\n')
    (home / "lexicons" / "web.toml").unlink()
    (home / "resumes").mkdir(exist_ok=True)
    (home / "resumes" / "resume.md").write_text("Splunk\nIncident response\n")
    (home / "facts.md").write_text("## Held\n" + "".join(f"- {h}\n" for h in held))
    (home / "jd.txt").write_text(posting)
    cli.main(["--home", str(home), "jobs", "intake", "--company", company, "--role", role,
              "--jd", str(home / "jd.txt")])
    return f"{company.lower()}-{role.lower()}"


def run(home, capsys, *argv):
    capsys.readouterr()
    code = cli.main(["--home", str(home), *argv])
    got = capsys.readouterr()
    return code, got.out + got.err


def cov(home, slug):
    return json.loads((home / "roles" / slug / "coverage.json").read_text())


CLOUD = """## Requirements
- Splunk
- Incident response
- Experience with cloud platforms (GCP and/or AWS)
"""


def test_a_list_of_alternatives_is_one_requirement(home, capsys):
    slug = setup(home, CLOUD, ["Splunk", "Incident response"])
    run(home, capsys, "jobs", "check", slug)
    code, out = run(home, capsys, "jobs", "score", slug)
    assert code == 0
    assert "required 2/3 held" in out              # was 2/4: GCP and AWS each a requirement
    assert "one each: aws or gcp" in out


def test_one_held_alternative_meets_the_requirement(home, capsys):
    slug = setup(home, CLOUD, ["Splunk", "Incident response", "AWS"])
    run(home, capsys, "jobs", "check", slug)
    _code, out = run(home, capsys, "jobs", "score", slug)
    assert "required 3/3 held" in out


def test_a_preferred_heading_with_two_nouns_opens_the_preferred_section(home, capsys):
    posting = ("Required Experience and Education:\n- Splunk\n- Incident response\n"
               "Preferred Experience and Education \n- Terraform\n")
    slug = setup(home, posting, ["Splunk", "Incident response"])
    run(home, capsys, "jobs", "check", slug)
    where = cov(home, slug)["term_sections"]
    assert where["terraform"] == "preferred"       # was required: the heading read as a plain line
    _code, out = run(home, capsys, "jobs", "score", slug)
    assert "required 2/2 held" in out and "preferred 0/1 held" in out


def test_requirement_lines_no_term_names_are_reported_beside_the_score(home, capsys):
    posting = CLOUD + "- A passion for technical documentation\n"
    slug = setup(home, posting, ["Splunk", "Incident response"])
    run(home, capsys, "jobs", "check", slug)
    _code, out = run(home, capsys, "jobs", "score", slug)
    assert "1 of 4 requirement line(s) name no known term and are NOT scored" in out


def test_an_abbreviation_and_a_firm_type_count_as_their_spelled_out_skill(home, capsys):
    posting = ("## Requirements\n- Splunk\n- Lead RCA reviews after incidents\n"
               "- Prior work in a managed service provider\n")
    slug = setup(home, posting, ["Splunk", "Root cause analysis", "Managed services"])
    run(home, capsys, "jobs", "check", slug)
    c = cov(home, slug)
    missing = {m["term"].lower(): m["held"] for m in c["missing"]}
    assert missing.get("root cause analysis") is True and "rca" not in missing
    assert missing.get("managed services") is True


def test_coverage_measured_against_the_base_resume_goes_stale_once_the_role_names_its_own(home, capsys):
    slug = setup(home, CLOUD, ["Splunk", "Incident response"])
    run(home, capsys, "jobs", "check", slug)
    (home / "resumes" / "tailored.md").write_text("Splunk\nIncident response\nAWS\n")
    meta_p = home / "roles" / slug / "meta.json"
    meta = json.loads(meta_p.read_text())
    meta["resume"] = "resumes/tailored.md"
    meta_p.write_text(json.dumps(meta))
    assert J.coverage_stale(CC.load(home), slug, cov(home, slug))
    code, out = run(home, capsys, "jobs", "score", slug)
    assert code != 0 and "stale" in out
    run(home, capsys, "jobs", "check", slug)
    assert cov(home, slug)["resume"].endswith("tailored.md")


def test_the_company_slug_is_never_a_missing_skill(home, capsys):
    posting = "## Requirements\n- Splunk\n- Deliver GuidePoint assessments to clients\n"
    slug = setup(home, posting, ["Splunk"], company="guidepointsecurity", role="ai")
    run(home, capsys, "jobs", "check", slug)
    assert "guidepoint" not in {m["term"].lower() for m in cov(home, slug)["missing"]}
    assert J.company_names({"company": "guidepointsecurity"}) >= {"guidepointsecurity", "guidepoint"}
    assert J.company_names({"company": "Red Canary"}) == {"Red Canary"}
