"""A Held item hard-wrapped mid-term ("Microsoft" / "365") holds neither, by design.
`ken doctor` names the break as a hint so the near miss is visible; it changes no exit code."""
from kenloop.career import facts as F

from conftest import doctor, item, run


def test_a_wrap_inside_a_held_item_is_named():
    sheet = "# Me\n\n## Held\n- Microsoft\n  365 admin\n- Python\n"
    assert F.held_wraps(sheet) == [(5, "Microsoft", "365")]
    assert not F.holds("microsoft 365", sheet)            # the rule the hint explains


def test_separate_items_comments_and_other_sections_are_not_wraps():
    sheet = ("## Held\n- Microsoft 365\n- Python\n<!-- a note\nspanning lines -->\n\n"
             "## Learning\n- Rate\n  limiting\n")
    assert F.held_wraps(sheet) == []


def test_a_sub_heading_inside_held_keeps_it_held_and_a_sibling_heading_ends_it():
    sheet = "## Held\n### Cloud\n- Azure\n  Sentinel\n## Planned\n- Splunk\n  ES\n"
    assert F.held_wraps(sheet) == [(4, "Azure", "Sentinel")]


def test_doctor_prints_the_hint_and_keeps_its_exit(cfg, home, capsys):
    (home / "facts.md").write_text("## Held\n- Python\n")
    code_clean = run(home, "doctor")[0]
    (home / "facts.md").write_text("## Held\n- Microsoft\n  365\n- Python\n")
    capsys.readouterr()
    code, d = doctor(home, capsys)
    found = item(d, "facts-wrap")
    assert found["level"] == "hint" and found["line"] == 3 and "'Microsoft' and '365'" in found["text"]
    assert code == code_clean


# --- held wraps read setext headings and rules -------------------------------------------------------

def test_held_wraps_reads_setext_headings_and_rules():
    from kenloop.career import facts as F
    assert F.held_wraps("# Me\n\nHeld\n----\n- Python and\n  Bash\n\nOther\n-----\n- x\n  y\n") == [(6, "and", "Bash")]
    assert F.held_wraps("## Held\n- a b\n---\n- c\n") == []

