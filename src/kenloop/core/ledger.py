"""Ledgers: the append-only JSON-lines records, read and written one way.

Every record kenloop keeps as history (the topic log, placements, recalls, renames, promotions,
questions asked, branch decisions, scouted branches) is a ledger. One reader and one writer give them
the same rules, which seven hand-written copies had drifted apart on (recall appended past a damaged
line; promotions refused while branches skipped):

- **read** returns (rows, problems). A line that cannot be decoded, parsed or checked is a PROBLEM,
  reported with its file and line number, never skipped in silence and never replayed half-read.
  A STRICT ledger raises instead: reading it in part changes meaning (a skipped revoke turns a
  withdrawn claim back on; a skipped rename splits a concept's history).
- **append** refuses past damage: a row appended to a ledger that cannot be read in full would be
  read against a record nobody can check.
- **no row from the future**: a row dated more than a day after today (a wrong system clock when it was
  written, or a hand-written row) is a PROBLEM like any other damage. Read as fact it would show an
  answer not yet given as fresh, and every view that ages evidence would compute a negative age. One
  day of grace: a row dated tomorrow is a clock or time-zone skew between two
  machines appending to one home, so it is READ, not damage, but it earns nothing until its date
  arrives (`learn.history` holds it back; the day it arrives, `rebuild` takes it in).
- **an append is whole and durable**: a file whose last line has no newline gets one first (else the
  row joins the line before it and both are lost), and the row is flushed to disk before the caller
  writes anything derived from it (concepts.json).
- **order is position**: a reader that needs "since X" uses the row's index in the file, never its
  date (two rows can share a day).
- Every ledger is DECLARED in `LEDGERS`; the declaration writes `.gitattributes` (`merge=union`, so
  two machines appending to one ledger merge line by line) and the docs' list of your data.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
from dataclasses import dataclass
from pathlib import Path

from . import home as H
from .errors import NewerValue, NotEvaluable


@dataclass(frozen=True)
class Ledger:
    file: str           # file name
    scope: str          # "home" (one per study home) or "topic" (one per topic directory)
    what: str           # one line for the docs
    strict: bool = False


LEDGERS = (
    Ledger("log.jsonl", "topic", "every answer, dialogue and taught concept: the study record"),
    Ledger("placement.jsonl", "topic", "placement answers on the topic's scale"),
    Ledger("recall.jsonl", "topic", "what you listed when recalling a concept's pieces"),
    Ledger("renames.jsonl", "topic", "concept renames, so history follows a renamed concept", strict=True),
    Ledger("regrades.jsonl", "topic", "corrections to a graded answer: which answer, the new result, who and why "
           "(the answer's own log row is never rewritten)", strict=True),
    Ledger("moves.jsonl", "topic", "concepts moved to another topic, so replay here skips their carried rows",
           strict=True),
    Ledger("promotions.jsonl", "topic", "interest concepts promoted to job skills, and revoked", strict=True),
    Ledger("assessments.jsonl", "topic", "outside assessments of a cert topic (a vendor practice test), per area: "
           "a second rater for the tutor's marks (never evidence)"),
    Ledger("marks.jsonl", "topic", "how an idea feels to you: problem, fuzzy, solid (last row wins; never evidence)"),
    Ledger("asks.jsonl", "home", "questions you asked and the rungs built under them"),
    Ledger("branches.jsonl", "home", "every branch decision: piece, before, topic, note, declined"),
    Ledger("scouts.jsonl", "home", "scouted (predicted) branches, decided through branches.jsonl"),
    Ledger("sessions.jsonl", "home", "the session journal: one closed study session per row (never evidence)"),
    Ledger("tutor_gaps.jsonl", "home", "misses the teaching caused, counted against the tutor (never evidence)"),
    Ledger("focus.jsonl", "home", "where `next` points: every pivot, its day and why (last row wins)", strict=True),
    Ledger("links.jsonl", "home", "how a concept in one topic relates to one in another: contains, related or "
           "before; a tutor row is a proposal until the learner confirms it", strict=True),
    Ledger("proposals.jsonl", "home", "where the tutor proposed to start, its evidence and the learner's verdict "
           "(never evidence)", strict=True),
    Ledger("curiosity.jsonl", "home", "curiosity conversations (never graded), their what-stuck lines, bridges into "
           "studied concepts and how each bridge did (the bridge is scored, never you)", strict=True),
    Ledger("trail.jsonl", "home", "the path from what started a study thread: each step down and back", strict=True),
)


def declared(name: str) -> Ledger:
    for d in LEDGERS:
        if d.file == name:
            return d
    raise KeyError(f"{name} is not a declared ledger (core/ledger.py LEDGERS)")


def gitattributes() -> str:
    """One merge=union line per declared ledger."""
    return "".join(f"{'topics/*/' if d.scope == 'topic' else ''}{d.file} merge=union\n" for d in LEDGERS)


def _lines(p: Path) -> tuple:
    """[(n, text)] and problems: a line that is not UTF-8 is a problem; the others still read."""
    raw = p.read_bytes()
    try:
        return [(n, t.rstrip("\r")) for n, t in enumerate(raw.decode("utf-8").split("\n"), 1)], []
    except UnicodeDecodeError:
        out, problems = [], []
        for n, b in enumerate(raw.split(b"\n"), 1):
            try:
                out.append((n, b.decode("utf-8").rstrip("\r")))
            except UnicodeDecodeError as e:
                problems.append(f"{p.name} line {n}: not UTF-8 (byte 0x{e.object[e.start]:02x} at offset {e.start})")
        return out, problems


_NEWER_SAID: set = set()      # said once per command (cli.dispatch clears it), not once per read


def _say_newer(what: str) -> None:
    if what not in _NEWER_SAID:
        _NEWER_SAID.add(what)
        H.warn(f"warn: {what}: a value this ken does not know, most likely written by a newer ken; the row "
               "is kept but not read as evidence here (upgrade ken, or fix the line if it was typed by hand)")


NEWER = "_newer"      # in memory only: a row a newer ken wrote, kept in place when the reader asks for it


def read(p: Path, check=None, keep_newer=False) -> tuple:
    """(rows, problems) from one ledger file; `check(row)` raises ValueError/KeyError/TypeError on a
    row it cannot accept. A missing file is ([], []): nothing recorded yet. A row a newer ken wrote
    (NewerValue) is left out, or with `keep_newer` kept in its place marked NEWER: a reader that counts
    rows by position (regrades name 'the n-th answer that day') must still see it (review 2026-12-05)."""
    p = Path(p)
    if not p.exists():
        return [], []
    lines, problems = _lines(p)
    rows = []
    for n, line in lines:
        if not line.strip():
            continue
        try:
            r = json.loads(line)
            if not isinstance(r, dict):
                raise TypeError("not a JSON object")
            if check:
                check(r)
            _not_future(r, GRACE_DAYS)
        except NewerValue as err:     # not damage: a newer ken's row, kept on disk, no credit here
            _say_newer(f"{'/'.join(p.parts[-2:])} line {n}: {err}")     # the topic too: log.jsonl is in each
            if keep_newer:
                rows.append({**r, NEWER: str(err)})
            continue
        except (ValueError, KeyError, TypeError) as err:
            problems.append(f"{p.name} line {n}: {err}")
            continue
        rows.append(r)
    if problems and declared_strict(p.name):
        raise NotEvaluable(f"{p} is damaged ({problems[0]}); it cannot be read in part, because a skipped "
                           "row would change what the rest means. Fix the line by hand")
    return rows, problems


GRACE_DAYS = 1      # a row this far ahead is skew between two clocks: read, but no credit until its day


def _not_future(r: dict, grace: int = 0) -> None:
    d = r.get("date")
    last = (H.today() + _dt.timedelta(days=grace)).isoformat()
    if isinstance(d, str) and H._ISO_DATE.fullmatch(d) and d > last:
        raise ValueError(f"dated {d}, {'more than a day ' if grace else ''}after today ({H.today().isoformat()}): the "
                         "clock was wrong when it was written, or the row was written by hand; fix the date (it is "
                         "never read as evidence)")


def id_clashes(rows, key: str = "id") -> list:
    """The ids more than one row carries, each as a sentence. Numbered rows are numbered from what one
    machine can see, so two machines that both append before a merge hand out the same number, and a
    later row naming it (a score, a decision) could mean either."""
    seen: dict = {}
    for r in rows:
        seen[r[key]] = seen.get(r[key], 0) + 1
    return [f"{key} {k} is on {n} rows (two machines numbered at once, then merged): give one of them, and the "
            "rows that name it, a free number by hand" for k, n in seen.items() if n > 1]


def declared_strict(name: str) -> bool:
    return any(d.file == name and d.strict for d in LEDGERS)


def append(p: Path, row: dict, check=None, verified: bool = False) -> dict:
    """Append one row; refused (NotEvaluable) when the ledger is already damaged. `verified`: the
    caller has just read the whole ledger and refused on damage itself (the study log's writers do),
    so it is not read twice."""
    p = Path(p)
    _rows, problems = ([], []) if verified else read(p, check)
    if problems:
        raise NotEvaluable(f"{len(problems)} damaged line(s) in {p.name} (first: {problems[0]}); nothing appended "
                           "past the damage. Fix the line, then try again")
    if check:
        check(row)
    _not_future(row)                  # what is written now is dated today: no grace for the writer
    p.parent.mkdir(parents=True, exist_ok=True)
    lead = ""
    if p.exists() and p.stat().st_size:
        with open(p, "rb") as fh:
            fh.seek(-1, os.SEEK_END)
            lead = "" if fh.read(1) == b"\n" else "\n"   # a hand edit left no newline: never join two rows
    with open(p, "a", encoding="utf-8") as fh:            # an append is the record's own unit
        fh.write(lead + json.dumps(row, ensure_ascii=False) + "\n")
        fh.flush()
        os.fsync(fh.fileno())         # on disk before anything derived from it (concepts.json) is written
    return row
