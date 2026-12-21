"""The session journal's rows (sessions.jsonl): the ledger, its row check and its reader.

A leaf the journal writes and the printout reads (a session printout fills from today's close),
so the printout does not import the journal, which imports the notes page, which imports the
printout. Nothing here is evidence: no credit, height or schedule reads the journal."""
from __future__ import annotations

from .core import home as H
from .core import ledger as LG

LEDGER = "sessions.jsonl"
COUNTS = ("minutes", "chunks", "acts", "why", "what", "woven", "digressions")


def path(cfg):
    return cfg.home / LEDGER


def check(row) -> None:
    H.iso_date(row["date"])
    if not isinstance(row.get("topic"), str) or not row["topic"]:
        raise ValueError("no topic")
    for k in COUNTS:
        v = row.get(k)
        if v is not None and (isinstance(v, bool) or not isinstance(v, int) or v < 0):
            raise ValueError(f"{k} {v!r}")
    if row.get("acts") is not None and row.get("chunks") is not None and row["acts"] > row["chunks"]:
        raise ValueError("more acts than chunks")
    p = row.get("perceived")
    if p is not None and (isinstance(p, bool) or p not in range(1, 6)):
        raise ValueError(f"perceived {p!r}")
    if not isinstance(row.get("felt", ""), str):
        raise ValueError("felt")
    if not (isinstance(row.get("three", []), list) and all(isinstance(x, str) for x in row.get("three", []))):
        raise ValueError("three")
    if not (isinstance(row.get("ideas", []), list) and all(isinstance(x, str) for x in row.get("ideas", []))):
        raise ValueError("ideas")


def rows(cfg, topic=None) -> list:
    return read(cfg, topic)[0]


def read(cfg, topic=None) -> tuple:
    """(rows, problems): the closed sessions (of one topic), and the damaged lines left out."""
    out, problems = LG.read(path(cfg), check)
    return [r for r in out if topic is None or r["topic"] == topic], problems
