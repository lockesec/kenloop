"""ken notes: every note a topic collected, listed and rendered to one page; close keeps it current."""
from kenloop.core import learn as L

from conftest import make_topic, run


def _topic(cfg, home):
    L.plan(cfg, "t", outlets=("career",))
    t = home / "topics" / "t"
    (t / "foundations").mkdir()
    (t / "foundations" / "d--alpha.md").write_text("# Foundations: Alpha\n\nThe ground.\n")
    (t / "print").mkdir()
    (t / "print" / "session-2030-03-18.md").write_text("# Session 18\n\n<script>alert(1)</script>\n")
    (t / "print" / "session-2030-03-20.md").write_text("# Session 20\n")
    (t / "dialogues" / ".graded").mkdir(parents=True)
    (t / "dialogues" / ".graded" / "copy.md").write_text("# grader copy\n")
    return t


def test_one_topic_lists_every_note_by_kind_newest_first(cfg, home, capsys):
    _topic(cfg, home)
    capsys.readouterr()
    assert run(home, "notes", "t")[0] == 0
    out = capsys.readouterr().out
    assert out.index("Session 20") < out.index("Session 18")          # newest first
    assert "Foundations: Alpha" in out and "grader copy" not in out    # hidden folders skipped
    assert "t: 3 note(s)" in out


def test_the_page_renders_every_note_and_links_it(cfg, home):
    _topic(cfg, home)
    assert run(home, "notes", "--html")[0] == 0
    index = (home / "notes" / "index.html").read_text()
    assert 'href="t/print/session-2030-03-20.html"' in index and 'href="t/foundations/d--alpha.html"' in index
    page = (home / "notes" / "t" / "print" / "session-2030-03-18.html").read_text()
    assert "<script>" not in page and "&lt;script&gt;" in page          # HTML in a note is text, never run
    assert 'href="../../index.html"' in page                           # a way back to the index


def test_close_refreshes_the_page(cfg, home, capsys):
    _topic(cfg, home)
    assert not (home / "notes" / "index.html").exists()
    assert run(home, "close", "t", "--three", "a", "--three", "b", "--three", "c")[0] == 0
    assert "notes page refreshed" in capsys.readouterr().out
    assert "Session 20" in (home / "notes" / "index.html").read_text()


def test_no_topics_reads_as_none_not_an_error(home, capsys):
    capsys.readouterr()
    assert run(home, "notes")[0] == 0
    assert "0 note(s) in 0 topic(s)" in capsys.readouterr().out


# --- a note with a topic and learner is refused ------------------------------------------------------

def test_note_with_a_topic_and_learner_is_refused(cfg, home, capsys):
    make_topic(cfg, home, "net", ["a :: one :: x"])
    code, out = run(home, "note", "net", "hello", "--learner", capsys=capsys)
    assert code == 64 and "no topic" in out.err

