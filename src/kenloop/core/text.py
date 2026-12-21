"""The characters that can lie on a screen, and the three places ken deals with them.

One table, three predicates, because there are three different jobs:

- ``for_terminal`` (display): everything ken prints goes through it, so text already stored (a note
  written by an older ken, a posting, a hand-edited file) cannot drive the terminal. Each terminal
  control character (C0 but tab and newline, DEL, C1 - ESC and BEL start title-setting and
  screen-clearing sequences), each bidirectional override or isolate (they reorder what is shown, so
  a line can read differently from what it holds), and a carriage return that would overwrite the
  line is replaced by U+FFFD; so is each invisible character that can carry hidden text (zero-width
  space, word joiner and invisible operators, BOM, and the tag characters, which spell out ASCII an
  assistant reads but a screen does not show). Zero-width joiners stay: emoji and scripts need them.
- ``refuse_unsafe`` (input): a command-line value holding one of the same characters is refused, the
  same fence ken-mcp keeps, so a value never enters a ledger in a form the screen would misreport.
- ``clean_posting`` (untrusted fetched text): kept, with each such character replaced by U+FFFD and
  each Unicode line or paragraph separator turned into a newline (they are layout there).
"""
from __future__ import annotations

import re

#: Bidirectional embeddings, overrides (U+202A-202E) and isolates (U+2066-2069).
BIDI = "‪-‮⁦-⁩"
#: C0 controls but tab, newline and carriage return; DEL; C1 controls.
CONTROL = "\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f"
#: Invisible characters that can hide text: zero-width space, word joiner and invisible operators,
#: BOM, and the tag block (ASCII spelled invisibly).
HIDDEN = "\u200b\u2060-\u2064\ufeff\U000e0000-\U000e007f"

_UNSAFE = re.compile(f"[{CONTROL}{BIDI}{HIDDEN}]")
_DISPLAY = re.compile(f"[{CONTROL}{BIDI}{HIDDEN}]|\r(?=[^\n])")
_POSTING = re.compile(f"[{CONTROL}{BIDI}{HIDDEN}\ud800-\udfff]")
_SEPARATOR = re.compile("[  ]")


def unsafe_chars(s: str) -> list:
    """The characters of ``s`` the screen could misreport, as U+XXXX names, in order, once each."""
    return list(dict.fromkeys(f"U+{ord(c):04X}" for c in _UNSAFE.findall(s)))


def for_terminal(s: str) -> str:
    """``s`` with each character that could drive or reorder the terminal replaced by U+FFFD; tab and
    newline stay, and so does a carriage return that ends the text or precedes a newline."""
    return _DISPLAY.sub("�", s)


def refuse_unsafe(value, what: str, exc):
    """``value`` unchanged, or ``exc`` raised when it is text holding a character the screen could
    misreport (terminal control or bidirectional override)."""
    if isinstance(value, str):
        bad = unsafe_chars(value)
        if bad:
            raise exc(f"{what} holds a control or bidirectional character ({', '.join(bad)}); "
                      f"remove it")
    return value


def clean_posting(s):
    """Fetched text with each lone surrogate (not encodable as UTF-8), terminal control and
    bidirectional override replaced by U+FFFD, and each line or paragraph separator made a newline.
    Tab, newline and carriage return stay: they are layout."""
    if not isinstance(s, str):
        return s
    return _SEPARATOR.sub("\n", _POSTING.sub("�", s))


class TerminalStream:
    """A text stream that passes every write through ``for_terminal``; everything else is the
    wrapped stream's."""

    def __init__(self, stream):
        self._stream = stream
        self.wrote = False              # whether the command printed anything (see cli._main)

    def write(self, s):
        self.wrote = self.wrote or bool(s)
        return self._stream.write(for_terminal(s) if isinstance(s, str) else s)

    def writelines(self, lines):
        for s in lines:                 # the wrapped stream's own writelines would pass them unread
            self.write(s)

    def __getattr__(self, name):
        return getattr(self._stream, name)
