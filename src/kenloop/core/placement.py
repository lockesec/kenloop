"""Placement rows (placement.jsonl): where a learner was probed on a topic's scale and how it went.

A leaf the on-ramp writes and others read (branches turns a missed rung into an offer), so a
reader does not import the on-ramp. Placement routes study and never earns credit."""
from __future__ import annotations

from . import home as H
from . import learn as L
from . import ledger as LG

RESULTS = ("pass", "partial", "miss")


def file(cfg, slug):
    return L.tdir(cfg, slug) / "placement.jsonl"


def check(r) -> None:
    H.iso_date(r["date"])
    if not (isinstance(r.get("rung"), int) and r.get("result") in RESULTS
            and isinstance(r.get("probe"), str) and isinstance(r.get("answer"), str)):
        raise ValueError("a placement row needs rung, result, probe and answer")


def read(cfg, slug) -> tuple:
    """(rows, problems). A line that cannot be read is reported, never skipped in silence."""
    return LG.read(file(cfg, slug), check)
