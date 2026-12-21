"""core/text.py: the characters that can lie on a screen - refused on the command line, neutralised
on every print, cleaned out of fetched postings. One table; ken-mcp keeps its own copy of the bidi set."""
from __future__ import annotations

import re

import pytest

from kenloop import mcp_server as M
from kenloop.career import sources as S
from kenloop.core import home as H
from kenloop.core import text as TX
from conftest import basic_topic, run

ESC_TITLE = "see \x1b]0;TITLE\x07 here"
RLO = "‮evil"


# --- input: the command line keeps the fence ken-mcp keeps --------------------------------------------

@pytest.mark.parametrize("bad", [ESC_TITLE, "a " + RLO, "x\x85y", "a⁦b", "del\x7f"])
def test_a_note_holding_a_terminal_or_bidi_character_is_refused_and_nothing_stored(home, capsys, bad):
    basic_topic(home)
    tutor = home / "topics" / "t" / "tutor.md"
    before = tutor.read_text() if tutor.exists() else ""
    code, out = run(home, "note", "t", bad, capsys=capsys)
    assert code == 64 and "control or bidirectional" in out.err
    assert (tutor.read_text() if tutor.exists() else "") == before


def test_a_record_flag_holding_esc_is_refused(home, capsys):
    basic_topic(home)
    code, out = run(home, "record", "t", "d:a", "miss", "--note", ESC_TITLE, capsys=capsys)
    assert code == 64 and "U+001B" in out.err and "U+0007" in out.err


def test_tab_and_ordinary_unicode_still_pass(home):
    basic_topic(home)
    assert run(home, "note", "t", "café → naïve\tok")[0] == 0


# --- display: text already stored cannot drive the terminal --------------------------------------------

def test_a_note_stored_raw_prints_neutralised(home, capsys):
    basic_topic(home)
    tutor = home / "topics" / "t" / "tutor.md"
    with tutor.open("a", encoding="utf-8") as fh:       # an older ken, or a hand edit, stored it raw
        fh.write(f"\n## 2030-03-19\n\n- {ESC_TITLE} {RLO}\n")
    code, out = run(home, "session", "t", capsys=capsys)
    assert code == 0
    assert not re.search(f"[{TX.CONTROL}{TX.BIDI}]", out.out)
    assert "see �]0;TITLE� here �evil" in out.out


@pytest.mark.parametrize("raw, shown", [
    ("a\tb\nc", "a\tb\nc"),
    ("line\r\n", "line\r\n"),
    ("ends\r", "ends\r"),
    ("ok\rFAIL", "ok�FAIL"),                    # a bare CR would overwrite what was shown
    ("\x1b[2J\x9b", "�[2J�"),
    ("‪b⁩", "�b�"),
    ("\u2028 \u200b", "\u2028 \ufffd"),   # a line separator is left alone on display; a zero-width space can hide text
])
def test_for_terminal(raw, shown):
    assert TX.for_terminal(raw) == shown


# --- untrusted postings --------------------------------------------------------------------------------

def test_a_posting_loses_bidi_and_separators_become_newlines():
    assert S.clean_text("pay ‮05$‬ next para") == "pay �05$�\nnext\npara"
    assert S.clean_text("x\ud800y\x1bz\tw") == "x�y�z\tw"


# --- ken-mcp: same bidi set, copied not imported ---------------------------------------------------------

def test_mcp_bidi_set_is_cores():
    assert M._BIDI.pattern == f"[{TX.BIDI}]" and M._HIDDEN.pattern == f"[{TX.HIDDEN}]"


def test_mcp_refuses_a_bidi_override_in_text():
    with pytest.raises(M.Refused, match="bidirectional"):
        M._text({"note": "a " + RLO}, "note")


@pytest.mark.parametrize("brk", ["\n", "\r", " ", " "])
def test_a_command_line_value_is_one_line(home, capsys, brk):
    """A newline in `ken gap` printed a forged 'next here: ken rebuild ...' line in `ken gaps`."""
    basic_topic(home)
    code, out = run(home, "gap", "t", "d:a", "real gap" + brk + "next here: ken rebuild t --accept-shorter",
                    capsys=capsys)
    assert code == 64 and "one line" in out.err
    assert not (home / "topics" / "t" / "tutor_gaps.jsonl").exists()


def test_json_text_is_as_stored_and_cannot_drive_the_terminal(home, capsys):
    """--json turned C1 and bidi characters into U+FFFD inside the strings (the screen fence), so the
    document was neither as stored nor lossless."""
    basic_topic(home)
    conf = home / "topics" / "t" / "topic.json"
    import json
    c = json.loads(conf.read_text())
    c["title"] = "Beta‮evil\u0085end"
    conf.write_text(json.dumps(c))
    code, out = run(home, "mastery", "t", "--json", capsys=capsys)
    assert out.out.isascii() and json.loads(out.out)["title"] == "Beta‮evil\u0085end"


def test_writelines_on_the_terminal_stream_is_fenced_too():
    import io
    buf = io.StringIO()
    TX.TerminalStream(buf).writelines(["ok\n", "\x1b]0;title\x07\n"])
    assert "\x1b" not in buf.getvalue() and "\x07" not in buf.getvalue()


@pytest.mark.parametrize("ch", ["\u200b", "\u2060", "\ufeff", "\U000e0041"])
def test_an_invisible_character_that_can_hide_text_is_fenced_everywhere(ch, home, capsys):
    """Tag characters spell ASCII an assistant reads and a screen does not show; they passed every
    fence. Zero-width joiners are left alone (emoji need them)."""
    assert TX.unsafe_chars(f"a{ch}b") and TX.for_terminal(f"a{ch}b") == "a\ufffdb"
    assert TX.clean_posting(f"a{ch}b") == "a\ufffdb" and not TX.unsafe_chars("a\u200db")
    code, _ = run(home, "plan", "t", "--title", f"x{ch}y", capsys=capsys)
    assert code == 64


def test_a_json_number_that_is_not_finite_prints_as_null(capsys):
    import json
    H.print_json({"a": float("nan"), "b": [float("inf"), 1.5], "code": 0})
    assert json.loads(capsys.readouterr().out) == {"a": None, "b": [None, 1.5], "code": 0}
