"""ken print: the tutor writes the pages, ken renders them. Self-contained HTML, nothing run."""
import pytest

from kenloop import printout as P
from kenloop.core import learn as L

from conftest import run


@pytest.fixture
def t(cfg, home):
    L.plan(cfg, "t")
    return cfg


def test_the_markdown_a_sheet_uses_renders():
    md = ("# Sheet\n\nA para *with* **bold** and `code`.\n\n## Terms\n\n| term | means |\n|---|---|\n| e | 2.718 |\n\n"
          "- one\n- two\n  wrapped\n\n1. first\n2. second\n\n> You said\n> this\n\n```\na -> b\n```\n\n---\n")
    h = P.render(md)
    assert "<h1>Sheet</h1>" in h and "<em>with</em>" in h and "<strong>bold</strong>" in h and "<code>code</code>" in h
    assert "<th>term</th>" in h and "<td>2.718</td>" in h
    assert "<ul><li>one</li><li>two wrapped</li></ul>" in h and "<ol><li>first</li><li>second</li></ol>" in h
    assert "<blockquote><p>You said this</p></blockquote>" in h and "<pre><code>a -&gt; b</code></pre>" in h
    assert "<hr>" in h


def test_html_in_the_source_is_text_and_no_script_link_survives():
    h = P.render("<script>alert(1)</script> [go](javascript:alert(1)) [ok](https://example.org) <!-- hidden -->")
    assert "<script>" not in h and "&lt;script&gt;" in h
    assert 'href="javascript' not in h and "go (javascript:alert(1))" in h
    assert '<a href="https://example.org">ok</a>' in h and "hidden" not in h


def test_a_page_has_its_title_and_fetches_nothing():
    p = P.page("# Reference sheet: X\n\nbody\n")
    assert "<title>Reference sheet: X</title>" in p and "<script" not in p and "http" not in p.split("<body>")[0]


def test_scaffold_writes_a_template_once(t, home, capsys):
    assert run(home, "print", "t", "--scaffold", "sheet")[0] == 0
    sheet = home / "topics" / "t" / "print" / "reference-sheet.md"
    assert sheet.read_text().startswith("# Reference sheet: ") and "## Easily confused" in sheet.read_text()
    sheet.write_text("# mine\n")
    run(home, "print", "t", "--scaffold", "sheet")
    assert sheet.read_text() == "# mine\n" and "exists; nothing written" in capsys.readouterr().out
    run(home, "print", "t", "--scaffold", "session")
    assert (home / "topics" / "t" / "print" / "session-2030-03-20.md").exists()


def test_print_renders_every_page_and_says_when_there_is_none(t, home, capsys):
    run(home, "print", "t")
    assert "nothing to print in t" in capsys.readouterr().out
    run(home, "print", "t", "--scaffold", "sheet")
    assert run(home, "print", "t")[0] == 0
    html = (home / "topics" / "t" / "print" / "reference-sheet.html").read_text()
    assert html.startswith("<!doctype html>") and "<h2>Easily confused</h2>" in html


def test_pdf_without_a_browser_is_not_evaluable_and_the_html_is_still_made(t, home, capsys, monkeypatch):
    monkeypatch.setattr(P.shutil, "which", lambda name: None)
    run(home, "print", "t", "--scaffold", "sheet")
    code = run(home, "print", "t", "--pdf")[0]
    assert code == 2 and "PDF not made: no Chrome or Chromium" in capsys.readouterr().out
    assert (home / "topics" / "t" / "print" / "reference-sheet.html").exists()


def test_scaffold_and_pdf_together_are_refused(t, home):
    assert run(home, "print", "t", "--scaffold", "sheet", "--pdf")[0] == 64
    assert not (home / "topics" / "t" / "print").exists()


def test_emphasis_never_reaches_into_a_link_address():
    assert P.render("[a](http://x/**y) and **b**") == '<p><a href="http://x/**y">a</a> and <strong>b</strong></p>'
    assert P.render("[**bold** label](https://e.org)") == '<p><a href="https://e.org"><strong>bold</strong> label</a></p>'


def test_a_bar_in_a_code_span_or_escaped_stays_in_its_cell():
    h = P.render("| a | b |\n|---|---|\n| `x|y` | z \\| w |")
    assert "<td><code>x|y</code></td><td>z | w</td>" in h


def test_comments_go_outside_fences_and_stay_inside():
    h = P.render("```\nkeep <!-- this --> text\n```\n<!-- gone -->after")
    assert "keep &lt;!-- this --&gt; text" in h and "gone" not in h and "<p>after</p>" in h


@pytest.mark.parametrize("src", ["[x](&#106;avascript:alert(1))", "[x](data:text/html,1)", "[x](VBScript:1)"])
def test_encoded_or_other_script_schemes_are_never_links(src):
    assert "href" not in P.render(src)


def test_a_session_scaffold_is_prefilled_from_the_record_and_refills_only_blanks(t, home, capsys):
    """XB-CC-310.g (ledger row 54): ideas, mode, close and what the next session opens on come from
    the day's log and close; a later run after the close fills the rest; the tutor's words stay."""
    (home / "topics" / "t" / "syllabus.md").write_text(
        "# T\n\n## Concepts\n- d :: Alpha :: the first idea\n- d :: Beta :: the second idea\n")
    assert run(home, "sync", "t")[0] == 0
    assert run(home, "taught", "t", "d:alpha", "--note", "worked example")[0] == 0
    assert run(home, "record", "t", "d:beta", "ok")[0] == 0
    capsys.readouterr()
    assert run(home, "print", "t", "--scaffold", "session")[0] == 0
    p = home / "topics" / "t" / "print" / "session-2030-03-20.md"
    md = p.read_text()
    assert "| ideas | Alpha; Beta |" in md and "| mode | teach 1, practice 1 |" in md
    assert "| close | three from memory, fuzzy point, felt |" in md          # no close yet: left blank
    assert "first cold recall of Alpha, due " in md                         # taught today -> next opener
    assert "no close recorded today" in capsys.readouterr().out
    p.write_text(md.replace("| mode | teach 1, practice 1 |", "| mode | my own words |"))
    assert run(home, "close", "t", "--three", "alpha is first", "--fuzzy", "why beta", "--perceived", "4")[0] == 0
    out = capsys.readouterr().out
    assert "--scaffold session` fills its ideas, close and next opener" in out
    assert run(home, "print", "t", "--scaffold", "session")[0] == 0
    md = p.read_text()
    assert "| close | three: alpha is first. fuzzy: why beta. felt: 4/5 |" in md
    assert "| mode | my own words |" in md                                    # the tutor's edit survives
    assert "- **why beta** (still fuzzy at the close)\n- first cold recall of Alpha" in md   # ken's own lines: refilled
    capsys.readouterr()
    assert run(home, "print", "t", "--scaffold", "session")[0] == 0
    assert "nothing left to fill" in capsys.readouterr().out and p.read_text() == md


def test_a_table_indented_under_a_bullet_renders_as_a_table_inside_it():
    """Dogfood 2026-11-30: every AI-901 foundations note showed its table as one line of pipes."""
    md = ("- **The four tasks** (checkout):\n  | task | output |\n  |---|---|\n  | classify | one label |\n"
          "  then more prose\n- next item\n")
    h = P.render(md)
    assert "|---" not in h and h.count("<li>") == 2
    assert "<li><strong>The four tasks</strong> (checkout):<table>" in h
    assert "<td>classify</td><td>one label</td>" in h and "</table>then more prose</li>" in h


def test_bold_around_a_code_span_still_pairs():
    """Dogfood 2026-11-30: **`ago(timespan)`** and **Reader on `Production`** showed their asterisks."""
    h = P._inline("**`ago(t)`** returns, **Reader on `Prod`** sees, `**not bold**` stays, *a `b` c*")
    assert "<strong><code>ago(t)</code></strong>" in h and "<strong>Reader on <code>Prod</code></strong>" in h
    assert "<code>**not bold**</code>" in h and "<em>a <code>b</code> c</em>" in h and "\x00" not in h


def test_a_branch_block_is_a_labelled_box_and_the_rest_flows_on():
    """Seth 2026-11-30: a tangent stays in the session where it happened, marked so it can be skipped."""
    md = ("Q: potholes?\n\n:::branch ai-internals (deeper than the exam)\n### You\n\n> how does **translation** work?\n\n"
          "| a | b |\n|---|---|\n| 1 | 2 |\n:::\n\nBack to the potholes.\n")
    h = P.render(md)
    assert '<aside class="branch"><p class="branch-label">Branch: ai-internals (deeper than the exam)</p>' in h
    assert "<blockquote><p>how does <strong>translation</strong> work?</p></blockquote>" in h
    assert h.index("<table>") < h.index("</aside>") < h.index("<p>Back to the potholes.</p>")
    assert ":::" not in h
    assert "Branch: a detour" in P.render(":::branch\nx\n:::\n")             # no label, still marked
    assert "<pre><code>:::branch\n:::</code></pre>" in P.render("```\n:::branch\n:::\n```\n")   # code stays code


def test_a_pipe_in_a_recorded_value_cannot_break_the_table():
    md, filled = P.fill(P.SESSION.format(title="T", date="d"), {"ideas": "a | b", "mode": "", "close": "", "next": []})
    assert "| ideas | a / b |" in md and filled == ["ideas"]


def test_a_tutor_line_in_next_session_makes_the_section_theirs():
    md = P.SESSION.format(title="T", date="d").replace(
        "## Next session opens on\n", "## Next session opens on\n\n- start with the diagram\n", 1)
    out, filled = P.fill(md, {"ideas": "", "mode": "", "close": "", "next": ["- **x** (still fuzzy at the close)"]})
    assert out == md and filled == []


def test_an_idea_re_taught_while_due_still_opens_the_next_session(t, home):
    """Dogfood 2026-11-30: AI-901 1.3.c was due 11-28 and re-taught 11-30; the opener was empty."""
    (home / "topics" / "t" / "syllabus.md").write_text("# T\n\n## Concepts\n- d :: Alpha :: the first idea\n")
    run(home, "sync", "t")
    assert P.today_facts(t, "t")["next"] == []
    run(home, "taught", "t", "d:alpha")
    cid = "d:alpha"
    state = L.load_state(t, "t")
    state["concepts"][cid]["due"] = "2030-03-18"          # already due when it was taught again
    L.save_state(t, "t", state)
    assert P.today_facts(t, "t")["next"] == ["- recall Alpha cold (re-taught today; due since 2030-03-18)"]
