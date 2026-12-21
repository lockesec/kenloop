"""ken print: the tutor writes the pages, ken renders them. Self-contained HTML, nothing run."""
import pytest

from kenloop import printout as P
from kenloop.core import learn as L

from conftest import make_topic, run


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
    """Ideas, mode, close and what the next session opens on come from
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
    """A tangent stays in the session where it happened, marked so it can be skipped."""
    md = ("Q: potholes?\n\n:::branch deep-learning (deeper than the exam)\n### You\n\n> how does **translation** work?\n\n"
          "| a | b |\n|---|---|\n| 1 | 2 |\n:::\n\nBack to the potholes.\n")
    h = P.render(md)
    assert '<aside class="branch"><p class="branch-label">Branch: deep-learning (deeper than the exam)</p>' in h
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


def test_an_idea_re_taught_while_due_still_opens_the_next_session(t, home, monkeypatch):
    """Dogfood 2026-11-30: AI-901 1.3.c was due 11-28 and re-taught 11-30; the opener was empty, then
    said 'due since 11-28'. Re-teaching moves the cold recall to the next day."""
    (home / "topics" / "t" / "syllabus.md").write_text("# T\n\n## Concepts\n- d :: Alpha :: the first idea\n")
    run(home, "sync", "t")
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-16")
    run(home, "taught", "t", "d:alpha")                                 # first recall due 03-17, missed
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-20")
    assert P.today_facts(t, "t")["next"] == []
    run(home, "taught", "t", "d:alpha")
    assert P.today_facts(t, "t")["next"] == [
        "- cold recall of Alpha, due 2030-03-21 (re-taught today: no credit before then)"]

# ---- an untouched page is not rendered again ----

@pytest.fixture
def chrome(monkeypatch):
    """A stand-in browser: writes the PDF it is asked for and remembers which page."""
    calls = []

    def fake_run(argv, **kw):
        target = next(a for a in argv if a.startswith("--print-to-pdf=")).split("=", 1)[1]
        open(target, "wb").write(b"%PDF stamped " + str(len(calls)).encode())
        calls.append(target.rsplit("/", 1)[-1])
    monkeypatch.setattr(P.shutil, "which", lambda name: "/fake/" + name)
    monkeypatch.setattr(P.subprocess, "run", fake_run)
    return calls


def test_pdf_renders_only_the_pages_that_changed(t, home, chrome, capsys):
    d = home / "topics" / "t" / "print"
    d.mkdir(parents=True)
    (d / "session-2030-03-18.md").write_text("# Old\n\nkept\n")
    (d / "session-2030-03-20.md").write_text("# New\n\ntoday\n")
    assert run(home, "print", "t", "--pdf")[0] == 0
    assert sorted(chrome) == ["session-2030-03-18.pdf", "session-2030-03-20.pdf"]
    old_pdf = (d / "session-2030-03-18.pdf").read_bytes()
    capsys.readouterr()
    (d / "session-2030-03-20.md").write_text("# New\n\ntoday, with more\n")
    assert run(home, "print", "t", "--pdf")[0] == 0
    assert chrome[2:] == ["session-2030-03-20.pdf"]                    # the untouched page is left alone
    assert (d / "session-2030-03-18.pdf").read_bytes() == old_pdf
    assert "1 unchanged, left alone" in capsys.readouterr().out
    (d / "session-2030-03-18.pdf").unlink()                            # a missing PDF is made again
    run(home, "print", "t", "--pdf")
    assert chrome[3:] == ["session-2030-03-18.pdf"]
    run(home, "print", "t", "--pdf", "--all")
    assert len(chrome) == 6


def test_html_only_runs_skip_unchanged_pages_too(t, home, capsys):
    d = home / "topics" / "t" / "print"
    d.mkdir(parents=True)
    (d / "a.md").write_text("# A\n")
    run(home, "print", "t")
    capsys.readouterr()
    run(home, "print", "t")
    assert "printed 0 page(s)" in capsys.readouterr().out and (d / "a.html").exists()


# ---- a second sitting the same day gets its own printout, from its own close ----

def test_a_second_sitting_gets_its_own_printout_filled_from_its_own_close(t, home, capsys):
    (home / "topics" / "t" / "syllabus.md").write_text("# T\n\n## Concepts\n- d :: Alpha :: a\n- d :: Beta :: b\n")
    run(home, "sync", "t")
    run(home, "taught", "t", "d:alpha")
    run(home, "close", "t", "--three", "alpha", "--fuzzy", "first fuzzy", "--idea", "d:alpha")
    assert run(home, "print", "t", "--scaffold", "session")[0] == 0
    run(home, "taught", "t", "d:beta")
    assert run(home, "print", "t", "--scaffold", "session", "--subject", "genai")[0] == 0
    d = home / "topics" / "t" / "print"
    second = (d / "session-2030-03-20-genai.md").read_text()
    assert second.startswith("# Session: t, 2030-03-20 (genai)") and "sitting 2 of the day" in second
    assert "| close | three from memory, fuzzy point, felt |" in second   # its close is not recorded yet
    assert "first fuzzy" not in second
    run(home, "close", "t", "--three", "beta", "--fuzzy", "second fuzzy", "--idea", "d:beta")
    run(home, "print", "t", "--scaffold", "session", "--subject", "genai", capsys=capsys)
    second = (d / "session-2030-03-20-genai.md").read_text()
    assert "| ideas | Beta |" in second and "three: beta" in second and "second fuzzy" in second
    assert "first fuzzy" not in second and "Alpha" not in second
    assert "first cold recall of Beta" in second
    run(home, "print", "t", "--scaffold", "session")                   # the first printout keeps its own close
    first = (d / "session-2030-03-20.md").read_text()
    assert "first fuzzy" in first and "second fuzzy" not in first


@pytest.mark.parametrize("argv", [["--scaffold", "session", "--subject", "Gen AI"],
                                  ["--scaffold", "sheet", "--subject", "x"], ["--subject", "x"],
                                  ["--scaffold", "session", "--all"]])
def test_subject_and_all_are_refused_where_they_mean_nothing(t, home, argv):
    assert run(home, "print", "t", *argv)[0] == 64


def test_a_sitting_whose_morning_closed_without_a_printout_takes_its_own_close(t, home, capsys):
    """Found in use 2026-12-05: the morning sitting paused after the warm-up and closed with no
    printout; the afternoon's printout, the first of the day, filled its close and opener from the
    MORNING close and counted both sittings' ideas. A printout takes the latest close of the day
    that no other printout has used, and a close that is not the day's first reads as a later
    sitting (ideas from its own close)."""
    (home / "topics" / "t" / "syllabus.md").write_text("# T\n\n## Concepts\n- d :: Alpha :: a\n- d :: Beta :: b\n")
    run(home, "sync", "t")
    run(home, "taught", "t", "d:alpha")
    run(home, "close", "t", "--three", "alpha", "--fuzzy", "morning fuzzy", "--idea", "d:alpha")
    run(home, "taught", "t", "d:beta")
    run(home, "close", "t", "--three", "beta", "--fuzzy", "afternoon fuzzy", "--idea", "d:beta")
    assert run(home, "print", "t", "--scaffold", "session", "--subject", "afternoon")[0] == 0
    md = (home / "topics" / "t" / "print" / "session-2030-03-20-afternoon.md").read_text()
    assert "afternoon fuzzy" in md and "morning fuzzy" not in md
    assert "| ideas | Beta |" in md and "Alpha" not in md


# --- printing: failed pdf renders, crlf, links and the session scaffold ------------------------------

def test_a_failed_pdf_render_is_tried_again_not_called_unchanged(cfg, home, monkeypatch, capsys):
    """A failing browser left the old PDF; the next run said 'unchanged, left alone'."""
    import os
    import subprocess
    from kenloop import printout as P
    make_topic(cfg, home, "t", ["d :: c :: x"])
    d = home / "topics" / "t" / "print"
    d.mkdir(parents=True)
    (d / "s.md").write_text("# One\n\nfirst\n")
    (d / "s.pdf").write_bytes(b"%PDF old")
    os.utime(d / "s.pdf", (1, 1))                                       # an old render
    monkeypatch.setattr(P.shutil, "which", lambda name: "/fake/" + name)

    def broken(argv, **kw):
        raise subprocess.CalledProcessError(1, argv, stderr=b"chrome: cannot open display")
    monkeypatch.setattr(P.subprocess, "run", broken)
    code, out = run(home, "print", "t", "--pdf", capsys=capsys)
    assert code == 2 and "cannot open display" in out.out and "out of date" in out.out
    code, out = run(home, "print", "t", "--pdf", capsys=capsys)        # the page is unchanged, the PDF is not
    assert code == 2 and "unchanged" not in out.out


def test_printout_renders_crlf_inline_code_comments_and_refuses_host_relative_links():
    from kenloop import printout as P
    assert P.page("# T\r\n\r\n- a\r\n- b\r\n") == P.page("# T\n\n- a\n- b\n")
    assert "&lt;!-- kept --&gt;" in P.render("use `<!-- kept -->` to hide a line <!-- gone -->")
    assert "gone" not in P.render("use `<!-- kept -->` to hide a line <!-- gone -->")
    assert "<a " not in P.render("[x](//evil.example/a)") and "<a " in P.render("[x](notes/a.html)")


def test_the_session_scaffold_says_when_damaged_lines_were_left_out(cfg, home, capsys):
    make_topic(cfg, home, "j", ["a :: Alpha :: x"])
    L.record(cfg, "j", "a:alpha", "ok", quiet=True)
    with (home / "topics" / "j" / "log.jsonl").open("a") as f:
        f.write("{not json\n")
    capsys.readouterr()
    run(home, "print", "j", "--scaffold", "session", capsys=None)
    assert "damaged line(s) in the study log" in capsys.readouterr().err

