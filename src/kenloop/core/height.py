"""Height: where an idea stands on the learner's pyramid, read from the record.

The pyramid (cognitive apprenticeship): at the base the tutor explains at length and the learner
interrupts; each step up the learner does more of the work, until the learner teaches it and the
tutor only probes. Height steers the conversation; it never moves credit, and it is never set or
felt: only unaided recall raises it, and a recall that misses steps it down one.

Height is per idea and per DEPTH (exam < mechanism < first-principles). The depth rule: an unaided
correct answer at depth D is evidence for every depth at or below D; a miss at D is evidence
against every depth at or above D. So an exam-level miss breaks all three; a first-principles miss
leaves exam-level standing alone.

  0 new      nothing recorded on the idea
  1 heard    taught, guessed, read through or answered with help, but no unaided recall holding
  2 held     an unaided recall is holding (or one step down from carried after a miss)
  3 carried  two or more unaided recalls in a row, spanning a week or more

The concept's record is its own topic's rows plus, read one way DOWN the ladder, the rows of every
concept that holds it through a confirmed `contains` link (lens model stage 2): crypto's recall of
symmetric keys covers the Sec+ line it holds; a Sec+ recall never raises crypto (going up, a slice is
only a partial cover, shown by `ken lens`, never pooled). Links plug in through COVERS (kenloop/links.py
registers one); a `:: same:` key alone pools nothing. Reading a link here moves no credit; each topic's
state still comes from its own log.
"""
from __future__ import annotations

import datetime as _dt

from . import fsrs
from . import home as H
from . import learn as L
from .errors import KenloopError

LEVELS = ("new", "heard", "held", "carried")
DEPTH_ORDER = {d: i for i, d in enumerate(L.DEPTHS)}
CARRIED_STREAK, CARRIED_SPAN_DAYS = 2, 7
NOT_RECALL = ("teach", "predict", "learn", "dialogue")


# The cover seam: fn(cfg, slug, cid) -> ([(topic, concept id)] that hold it, [problem]). A module
# registers one at import (kenloop/links.py); with none, a concept reads its own rows only.
COVERS: list = []


def register_cover(fn) -> None:
    if fn not in COVERS:
        COVERS.append(fn)


def holders(cfg, slug, cid) -> tuple:
    """([(topic, concept id)] whose evidence covers this concept, [problem]). A holder topic whose
    record is damaged or drifted (topic_damage) lends nothing, and why is in the problems: the one
    trust boundary every reader of cover evidence goes through (the lens refused a
    damaged holder while height and session still lent from its readable rows)."""
    out, problems, damage = [], [], {}
    for fn in COVERS:
        got, bad = fn(cfg, slug, cid)
        problems += bad
        for e in got:
            if e in out:
                continue
            t = e[0]
            if t != slug and t not in damage:
                damage[t] = topic_damage(cfg, t)
                problems += [f"{t} not lent: {why}" for why in damage[t]]
            if not damage.get(t):
                out.append(e)
    return out, problems


def own_rows(cfg, slug, cid) -> list:
    """The concept's rows in its own topic, under its current name."""
    return [r for r in L.history(cfg, slug)[0] if r["concept"] == cid]


def idea_rows(cfg, slug, cid, held_by=None) -> list:
    """Its own rows plus its holders', by date (stable: each log keeps its own order). A holder's row
    is tagged `via` so a reader can say where the evidence came from."""
    rows = own_rows(cfg, slug, cid)
    for t, k in (holders(cfg, slug, cid)[0] if held_by is None else held_by):
        rows += [{**r, "concept": cid, "via": f"{t}/{k}"} for r in own_rows(cfg, t, k)]
    return sorted(rows, key=lambda r: r["date"])


def height_of(rows, depth: str) -> tuple:
    """(level 0-3, why) at `depth` from the idea's rows in order."""
    want = DEPTH_ORDER[depth]
    h, streak, days, why = 0, 0, [], "nothing recorded yet"
    marked = None             # the last counted answer asked deeper than its line's setting
    reps = L.repeats(rows)
    if len(reps) != len(rows):  # what zip(strict=True) guaranteed; that needs 3.10, we support 3.9
        raise ValueError(f"repeats() returned {len(reps)} flags for {len(rows)} rows")
    for r, rep in zip(rows, reps):
        f = L.facets(r)
        q = DEPTH_ORDER[f["qdepth"]]
        if r.get("mode") in NOT_RECALL or (rep and f["ok"]):
            if h == 0:
                h, why = 1, f"{r.get('mode') or 'answered'} on {r['date']}, no unaided recall yet"
            continue
        if f["unaided_ok"]:
            if q < want:
                if h == 0:            # a shallower answer says nothing about this depth, but it was heard
                    h, why = 1, f"unaided recall on {r['date']} at {f['qdepth']} depth; none at {depth} yet"
                continue
            streak += 1
            days.append(r["date"])
            if r.get("above_setting"):
                marked = r
            span = (_dt.date.fromisoformat(days[-1]) - _dt.date.fromisoformat(days[0])).days
            up = 3 if streak >= CARRIED_STREAK and span >= CARRIED_SPAN_DAYS else 2
            if up >= h:
                h = up
                why = (f"{streak} unaided recall(s) in a row over {span} day(s), last {r['date']}" if up == 3
                       else f"unaided recall on {r['date']} holding" + (f" ({streak} in a row)" if streak > 1 else ""))
        else:
            if q > want:
                if h == 0:            # a deeper miss says nothing against this depth, but it was heard
                    h, why = 1, f"{L.result_of(r)} on {r['date']} on a deeper ({f['qdepth']}) question; nothing yet at {depth}"
                continue
            streak, days, marked = 0, [], None
            h = max(1, h - 1)
            how = (" with help" if f["assisted"] or r.get("lookup") else " guessed" if f["guess"]
                   else f" in {r['mode']} mode" if f["massed"] or f["dialogue"] or f["taught"] or f["predicted"]
                   else "") if f["ok"] else ""
            why = (f"{L.result_of(r)}{how} on {r['date']} ({r.get('depth') or f['qdepth']} question); "
                   + ("not an unaided recall, so " if how else "") + "stepped down")
    if marked is not None and h >= 2:
        why += (f"; asked at {marked['depth']} on {marked['date']}, deeper than the line's {marked['above_setting']} "
                "setting (the tutor's call, marked on the row)")
    return h, why


# Grey is a number, not a category: what is learned fast for an exam is forgotten fast too. The
# scheduler's own forgetting curve says how much of a held concept is likely still there; the bands only name ranges of it, and
# the number is always printed beside them.
# fresh = at or above the retention the scheduler aims for.
BANDS = ((fsrs.DESIRED_RETENTION, "fresh"), (0.7, "fading"), (0.0, "faded"))


def recall_now(cfg, slug, cid) -> tuple:
    """(predicted recall today 0-1 or None, last review day or ""): FSRS retrievability from the
    concept's stability and the days since its last scheduled review (fsrs.last_review). None when nothing was ever scheduled,
    or when the last review reads after
    today (a clock that moved back): absence, never 0 and never fresh. A PREDICTION with default
    parameters, not fitted to this learner."""
    c = L.load_state(cfg, slug)["concepts"][cid]
    s, last = c.get("stability"), fsrs.last_review(c)
    if not (s and last):
        return None, ""
    age = (H.today() - last).days
    if age < 0:
        return None, ""
    return fsrs.retrievability(float(s), age), last.isoformat()


def standing(cfg, slug, cid) -> tuple:
    """(band, text): how the concept's own evidence reads today. The last answer missed (taught again
    before it is asked cold: the `reteach` mark) reads `missed`, whatever the curve says: FSRS puts
    recall at 100% on the day of ANY review, a miss included, and a miss read as fresh is the one
    reading that must never happen. Otherwise the predicted-recall band, or UNMEASURED."""
    c = L.load_state(cfg, slug)["concepts"][cid]
    if c.get("reteach"):
        return "missed", f"missed on {c['reteach']}: re-teach it before it counts"
    if c.get("retaught"):
        # taught again after the miss: the teaching is not a recall, so it still reads missed until a
        # cold, unaided answer decides it (it read 100% fresh on the re-teach day)
        return "missed", f"re-taught on {c['retaught']} after a miss: the next cold recall decides it"
    r, last = recall_now(cfg, slug, cid)
    return band(r) or "UNMEASURED", recall_text(r, last)


# worst first: what a view sorts by and what `re-check` keys on
STANDING_ORDER = ("missed", "UNMEASURED", "faded", "fading", "fresh")


def faded(cfg, slug) -> list:
    """[(concept id, predicted recall)] for the tested concepts whose recall now reads faded: what a
    returning learner should re-check before building on it. Missed concepts are left out: the
    review list already asks for them."""
    out = []
    for cid, c in L.load_state(cfg, slug)["concepts"].items():
        if not c.get("tested", c.get("attempts")) or c.get("reteach") or c.get("retaught"):
            continue
        r = recall_now(cfg, slug, cid)[0]
        if band(r) == "faded":
            out.append((cid, r))
    return out


def topic_damage(cfg, slug) -> list:
    """Why this topic's record cannot be lent as evidence right now: damaged log rows, or a derived
    state that has drifted from the log. [] when it reads in full and matches."""
    try:
        drifted, problems = L.audit(cfg, slug)
    except KenloopError as e:         # a NotEvaluable or a damaged topic.json: never lent
        return [f"{slug}: {e}"]
    out = [f"{slug}: {p}" for p in problems]
    if drifted:
        out.append(f"{slug}: derived state drifted from the log for {len(drifted)} concept(s) "
                   f"(`{H.PROG} rebuild {slug}`)")
    return out


def band(r) -> str:
    return "" if r is None else next(name for floor, name in BANDS if r >= floor)


def pct(r) -> int:
    """Recall as a whole percent, rounded DOWN so the number never reads above its band (0.696 is 69%,
    faded; rounded it printed 70% beside 'faded')."""
    return int(r * 100 + 1e-9)


def recall_text(r, last) -> str:
    if r is None:
        return "predicted recall UNMEASURED (never reviewed on the schedule)"
    return f"last reviewed {last}, predicted recall now {pct(r)}% ({band(r)})"


def height(cfg, slug, cid, depth=None) -> tuple:
    """(level, label, why, depth) for one concept, at its resolved depth unless one is given."""
    c = L.load_state(cfg, slug)["concepts"][cid]
    d = depth or L.question_depth(cfg, slug, c, "practice")
    held_by, bad = holders(cfg, slug, cid)
    n, why = height_of(idea_rows(cfg, slug, cid, held_by), d)
    if bad:
        more = f" (+{len(bad) - 1} more)" if len(bad) > 1 else ""
        why += f"; cover NOT EVALUABLE ({bad[0]}{more}), so only what resolved is read"
    return n, LEVELS[n], why, d
