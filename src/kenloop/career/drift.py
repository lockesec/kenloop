"""A role's score and coverage as stored: whether the fit score still describes the posting
(the posting text pinned at score time, the board's change date) and the coverage report's shape.

A leaf: it reads a role's files and imports nothing else from the job search, so build and demand
can read it without importing jobs (which imports both)."""
from __future__ import annotations

import re

from ..core import home as H
from ..core.errors import NotEvaluable
from . import roles as R


def jd_sha(text: str) -> str:
    """A hash of the text with whitespace normalised (runs collapsed, lines stripped, blank lines
    and CRLF differences gone), so re-spacing a posting is not a change to it."""
    import hashlib
    lines = (re.sub(r"[ \t\u00a0\u2007\u202f]+", " ", ln).strip() for ln in (text or "").splitlines())
    return hashlib.sha256("\n".join(ln for ln in lines if ln).encode("utf-8")).hexdigest()[:16]


def stored_jd_sha(cfg, slug):
    jd_file = R.role_dir(cfg, slug) / "jd.txt"
    text = H.read_text(jd_file, "posting") if jd_file.exists() else ""
    return jd_sha(text) if text.strip() else None


def _scored_on(meta):
    """The day of the latest score: `scored_on` when the score pinned it, else the newest
    "scored" line in the history (a score older than the pin)."""
    if meta.get("scored_on"):
        return meta["scored_on"]
    for h in reversed(meta.get("history", [])):
        m = re.match(r"(\d{4}-\d{2}-\d{2}) scored ", h)
        if m:
            return m.group(1)
    return None


def score_drift(cfg, slug, meta) -> tuple:
    """Whether a role's fit score still describes its posting. Returns (reasons, unpinned):
    `reasons` lists why the score is stale (the stored posting text is not the text that was
    scored, or the board reported a changed posting after the score); `unpinned` is set when the
    score predates pinning, so whether the posting moved under it cannot be told. A role with no
    score has nothing to drift: ([], None).

    Why (2026-11-20): a role scored 4.7 as "Vulnerability Management Analyst" was rewritten as
    "Threat Exposure Analyst" with AWS and data science required, its stored text replaced, and
    it was built and sent on the old score."""
    if meta.get("fit_score") is None:
        return [], None
    reasons = []
    on = _scored_on(meta)
    pinned = meta.get("scored_jd_sha")
    now = stored_jd_sha(cfg, slug)
    if pinned and now and pinned != now:
        reasons.append(f"the stored posting text is not the text scored on {on or 'an unknown day'}")
    changed = meta.get("board_changed")
    if changed and (on is None or changed >= on):
        reasons.append(f"the board reported a changed posting on {changed}"
                       + (f", on or after the score on {on}" if on else ""))
    unpinned = None
    if not pinned and not reasons:
        unpinned = (f"scored {on or 'on an unknown day'} before scores pinned the posting text: "
                    "whether the posting changed since cannot be told; re-read it, then re-score")
    return reasons, unpinned


def rescore_hint(slug) -> str:
    return f"re-read the posting, then `{H.PROG} jobs score {slug} --fit N` to re-pin it"


def load_coverage(cfg, slug):
    """coverage.json, None if absent; NOT EVALUABLE if its fields have the wrong types."""
    p = R.role_dir(cfg, slug) / "coverage.json"
    cov = H.read_json(p, "coverage")
    if cov is None:
        return None
    ok = (isinstance(cov, dict) and isinstance(cov.get("pct"), (int, float)) and not isinstance(cov.get("pct"), bool)
          and all(isinstance(cov.get(k), int) for k in ("covered", "denom"))
          and isinstance(cov.get("present"), list) and isinstance(cov.get("equiv"), list)
          and isinstance(cov.get("missing"), list)
          and all(isinstance(m, dict) and isinstance(m.get("term"), str) and isinstance(m.get("held"), bool)
                  for m in cov["missing"]))
    if not ok:
        raise NotEvaluable(f"{p} is damaged (wrong field types); re-run `{H.PROG} jobs check {slug}`")
    return cov
