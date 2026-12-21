"""Reviews, dates and graduation evidence; misconceptions and calibration views.

Split out of core/learn.py; `learn` re-exports every name, so `L.<name>` still
works for callers. Kernel names are reached through `L.` so the kernel stays the one home of the
record and its rules."""
from __future__ import annotations

from collections import Counter
from datetime import date

from . import fsrs
from . import home as H
from . import learn as L
from .errors import (
    NOT_EVALUABLE,
    OK,
    Drifted,
    NotEvaluable,
    UsageError,
)

CALIB_MIN = 5     # answers at one confidence level before calibration names a verdict (like misconceptions' 3)
CALIB_LINE = 0.8  # high confidence should be right at least this often, low confidence at most
SCHED_MIN = 200   # scheduled reviews (all topics) before the schedule's calibration names a verdict: at 100
                  # a bin of 20 answers still spans about +-0.2, wider than the gaps it would report
SCHED_GAP = 0.1   # a bin whose predicted and actual recall differ by more than this is named
SCHED_BINS = ((0.0, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.01))


def schedule_calibration(cfg, slug) -> int:
    """Does the schedule's predicted recall match what happened? Replays every topic's log with
    the default FSRS parameters and compares, per bin, predicted recall with the share of those
    reviews recalled (an Again is a miss, a partial, or a correct that was guessed, hinted or read).
    The parameters are shared by every topic, so the verdict reads the pooled reviews; the topic's
    own line is shown beside it. NOT EVALUABLE (2) when a topic's log could not be read."""
    pooled, mine, unread = [], [], []
    for t in L.topics(cfg):
        got: list = []
        try:
            _new, probs = L.replay(cfg, t, L.load_state(cfg, t), got)
        except (NotEvaluable, OSError, ValueError) as e:
            unread.append(f"{t} ({e})")
            continue
        if probs:
            unread.append(f"{t} ({len(probs)} log problem(s))")
        pooled += got
        if t == slug:
            mine = got
    print("schedule (predicted recall at each review vs recalled):")
    for label, xs in ((slug, mine), ("all topics", pooled)):
        if xs:
            print(f"  {label}: {len(xs)} review(s), predicted {sum(r for r, _ in xs) / len(xs):.2f}, "
                  f"recalled {sum(ok for _, ok in xs) / len(xs):.2f}")
        else:
            print(f"  {label}: no review the schedule made a prediction for yet")
    gaps = []
    for lo, hi in SCHED_BINS:
        b = [(r, ok) for r, ok in pooled if lo <= r < hi]
        if b:
            pr, ac = sum(r for r, _ in b) / len(b), sum(ok for _, ok in b) / len(b)
            print(f"    predicted {lo:.1f}-{min(hi, 1.0):.1f}: {len(b):4} review(s), predicted {pr:.2f}, recalled {ac:.2f}")
            if abs(pr - ac) > SCHED_GAP:
                gaps.append(f"{lo:.1f}-{min(hi, 1.0):.1f} ({pr:.2f} predicted, {ac:.2f} recalled)")
    if unread:
        print(f"  NOT EVALUABLE for {len(unread)} topic(s) whose log could not be read: {', '.join(unread)}")
    elif len(pooled) < SCHED_MIN:
        print(f"  {len(pooled)} review(s): too few for a verdict on the schedule (needs {SCHED_MIN}); "
              "the parameters stay at their defaults")
    elif gaps:
        print(f"  MISCALIBRATED: the schedule's predicted recall is off by more than {SCHED_GAP} in "
              + "; ".join(gaps))
    else:
        print(f"  the schedule's predicted recall is within {SCHED_GAP} of what happened in every bin")
    return NOT_EVALUABLE if unread else OK


def suspects(cfg, slug, state=None, rows=None) -> dict:
    """{whole: (piece, date)}: a whole (a `part-of` target) is SUSPECT when one of its pieces was
    last answered wrong after the whole's latest unaided correct answer. A broken piece casts doubt
    on the whole it makes up. Read from the log, so nothing is stored and nothing is revoked: the
    whole is reviewed sooner and cannot graduate until the piece is answered right again."""
    state = state or L.load_state(cfg, slug)
    rows = L.history(cfg, slug)[0] if rows is None else rows
    cons = state["concepts"]
    last, last_ok = {}, {}
    for r in sorted(rows, key=lambda r: r["date"]):
        f = L.facets(r)
        if f["massed"] or f["dialogue"] or f["taught"] or f["predicted"]:
            continue                       # a read-through or a dialogue is not an answer
        last[r["concept"]] = (r["date"], f["ok"])
        if f["unaided_ok"]:
            last_ok[r["concept"]] = r["date"]
    out = {}
    for pid, c in cons.items():
        whole = c.get("part_of")
        if not whole or whole == pid or whole not in cons or whole not in last_ok:
            continue
        day, ok = last.get(pid, ("", True))
        if not ok and day >= last_ok[whole] and (whole not in out or day > out[whole][1]):
            out[whole] = (pid, day)
    return out


def due_list(cfg, slug, today=None) -> list:
    """Concepts due for review, earliest first; then any SUSPECT whole (a piece of it broke since
    you last got it right) not already due, marked `suspect`: it is reviewed now, while its stored
    schedule is left as replay derives it."""
    today = today or H.today()
    state = L.load_state(cfg, slug)
    rows = [(cid, c) for cid, c in state["concepts"].items() if L.due_now(c, today.isoformat())]
    rows.sort(key=lambda x: (x[1].get("due") or "", x[0]))
    listed = {cid for cid, _c in rows}
    for whole, (piece, day) in sorted(suspects(cfg, slug, state).items()):
        if whole not in listed:
            rows.append((whole, dict(state["concepts"][whole], suspect=[piece, day])))
    return rows


def _late(days: int) -> str:
    return f"{days} day(s)" if days < 14 else f"{days // 7} week(s)" if days < 60 else f"{days // 30} month(s)"


def due_data(cfg, slug=None, limit=20, lane=None) -> dict:
    """What is due, per topic: each shown row with its date, lateness, badge and why it is listed
    (a suspect whole, a re-teach), and how many rows --limit held back."""
    if not slug and not L.topics(cfg):
        return {"empty_home": True, "off_schedule": [], "topics": [], "limit": limit, "code": NOT_EVALUABLE}
    if slug and lane:
        raise UsageError("give a topic or --lane, not both")
    off = [] if slug else [{"topic": t, "passed": L.passed_on(cfg, t)} for t in L.topics(cfg)
                           if L.off_schedule(cfg, t) and (lane is None or L.lane_of(cfg, t) == lane)]
    topics, code = [], OK
    for t in ([slug] if slug else L.scheduled_topics(cfg, lane)):
        rows = due_list(cfg, t)
        shown = rows[:limit] if limit else rows
        out = []
        for cid, c in shown:
            late = (H.today() - date.fromisoformat(c["due"])).days if c.get("due") else None
            out.append({
                "concept": cid, "due": c.get("due"), "days_late": max(late, 0) if late is not None else None,
                "badge": L.badge(c),
                "suspect": {"piece": c["suspect"][0], "date": c["suspect"][1]} if c.get("suspect") else None,
                "reteach": ({"date": c["reteach"], "piece": c.get("reteach_piece")} if c.get("reteach") else None),
            })
        chk = L.log_check(cfg, t)
        topics.append({"topic": t, "due": len(rows), "minutes": 2 * len(rows), "rows": out,
                       "held_back": len(rows) - len(shown), "log": chk})
        code = max(code, chk["code"])
    return {"empty_home": False, "off_schedule": off, "topics": topics, "limit": limit, "code": code}


def due_lines(d, home="") -> list:
    """The text view of ``due_data``; its wording is pinned once, in test_cli_output."""
    if d["empty_home"]:
        return [f"NOT EVALUABLE nothing to review: 0 topic(s) in {home}; "
                "an empty home has no reviews due, which is not the same as none being due"]
    out = [f"{x['topic']}: complete (exam passed {x['passed']}), off the schedule; "
           f"`{H.PROG} due {x['topic']}` still reviews it" for x in d["off_schedule"]]
    for t in d["topics"]:
        out.append(f"{t['topic']}: {t['due']} due" + (f" (~{t['minutes']} min)" if t["due"] else ""))
        for r in t["rows"]:
            why = (f"  suspect: its piece {r['suspect']['piece']} was answered wrong on {r['suspect']['date']}"
                   if r["suspect"] else "")
            if r["reteach"]:
                rt = r["reteach"]
                what = (f"partial on {rt['date']}, missing: {rt['piece']}; teach that piece"
                        if rt["piece"] else f"missed {rt['date']}; teach it")
                why += (f"  RE-TEACH FIRST: {what} (`{H.PROG} taught {t['topic']} {r['concept']}`), "
                        "and its cold recall is due the day after")
            late = f" ({_late(r['days_late'])} late)" if r["days_late"] else ""
            out.append(f"  {r['concept']}  due {r['due'] or 'unscheduled'}{late}  [{r['badge']}]{why}")
        if t["held_back"]:
            out.append(f"  … {t['held_back']} more held back by --limit {d['limit']}")
    return out


def due(cfg, slug=None, limit=20, lane=None, as_json=False) -> int:
    d = due_data(cfg, slug, limit, lane)
    if as_json:
        H.print_json(d)
    elif lines := due_lines(d, cfg.home):
        print("\n".join(lines))
    for t in d["topics"]:
        L.warn_log(t["topic"], t["log"])
    return d["code"]


WARMUP = 4      # cold recalls that open a session; more drains it before the lesson


def warmup_data(cfg, slug, n=WARMUP) -> dict:
    """The few due concepts to open a session with, most likely forgotten first (predicted recall now;
    taught and never recalled counts as 0), taking a new domain each time while there is one. What must
    be taught again before it is asked cold is listed apart and never counts toward the n."""
    today = H.today()
    rows = due_list(cfg, slug)
    ask = []
    for cid, c in rows:
        if c.get("reteach"):
            continue
        r = fsrs.retrievability(c["stability"], (today - fsrs.last_review(c)).days) if c.get("stability") else None
        ask.append({"concept": cid, "domain": c.get("domain", ""), "due": c.get("due"),
                    "recall_pct": None if r is None else round(100 * r)})
    ask.sort(key=lambda x: (x["recall_pct"] or 0, x["due"] or "", x["concept"]))
    turn: dict = {}
    for x in ask:                          # the k-th pick of its domain: every domain's first before any second
        x["turn"] = turn[x["domain"]] = turn.get(x["domain"], 0) + 1
    picks = sorted(ask, key=lambda x: x["turn"])[:n]
    chk = L.log_check(cfg, slug)
    return {"topic": slug, "due": len(rows), "waiting": len(ask) - len(picks),
            "warmup": [{k: x[k] for k in ("concept", "due", "recall_pct")} for x in picks],
            "reteach": [{"concept": cid, "date": c["reteach"], "piece": c.get("reteach_piece")}
                        for cid, c in rows if c.get("reteach")],
            "log": chk, "code": chk["code"]}


def warmup_lines(d) -> list:
    if not d["due"]:
        return [f"{d['topic']}: nothing is due, so no warm-up"]
    out = [f"{d['topic']}: warm-up, {len(d['warmup'])} of {d['due']} due; ask each cold, before any teaching on it"]
    for x in d["warmup"]:
        why = "taught, never recalled yet" if x["recall_pct"] is None else f"predicted recall now {x['recall_pct']}%"
        out.append(f"  {x['concept']}  {why}")
    for x in d["reteach"]:
        out.append(f"  teach again first, do not ask cold: {x['concept']}" + (f" (missing: {x['piece']})" if x["piece"] else ""))
    if d["waiting"]:
        out.append(f"  {d['waiting']} more can wait: ask one just before the part of the lesson that builds on it, "
                   "or next session")
    return out


def warmup(cfg, slug, n=WARMUP, as_json=False) -> int:
    d = warmup_data(cfg, slug, n)
    if as_json:
        H.print_json(d)
    else:
        print("\n".join(warmup_lines(d)))
    L.warn_log(slug, d["log"])
    return d["code"]


def breadth_ok(c) -> bool:
    bt = c.get("by_type") or {}
    if not bt:
        return False            # no typed attempts: breadth was never tested, so it has not passed
    return sum(1 for v in bt.values() if v["attempts"] and v["correct"] / v["attempts"] >= L.BREADTH_RATE) >= L.BREADTH_TYPES


def interference_ok(rows, cid) -> bool:
    """A first-look unaided correct on a day when >= 3 other concepts were also studied. "Studied"
    means an attempt at retrieval, right or wrong, hinted or a guess: a read-through (learn mode)
    or a dialogue retrieves nothing, so it cannot make a session mixed."""
    rows = sorted(rows, key=lambda r: r["date"])
    by_day: dict = {}
    for r in rows:
        f = L.facets(r)
        if not (f["massed"] or f["dialogue"] or f["taught"] or f["predicted"]):
            by_day.setdefault(r["date"], set()).add(r["concept"])
    return any(r["concept"] == cid and not rep and L.facets(r)["unaided_ok"]
               and len(by_day.get(r["date"], set()) - {cid}) >= L.INTERFERENCE_OTHERS
               for r, rep in zip(rows, L.repeats(rows)))


def graduation_evidence(cfg, slug) -> dict:
    """Which mastered concepts passed every evidence gate (retention, breadth, interference),
    from a VALIDATED view only: it refuses (never answers for a subset) when the log was not
    read in full or the cached mastery disagrees with a full replay. What the evidence may be
    used for (a facts.md line) is the career sidecar's business."""
    state = L.load_state(cfg, slug)
    rows, _p = L.history(cfg, slug)
    drifted, problems = L.audit(cfg, slug, state)
    if problems:
        raise NotEvaluable(f"{slug}: {len(problems)} log problem(s) (first: {problems[0]}); the record was not read "
                           f"in full, so no graduation is offered; fix the log, then `{H.PROG} rebuild {slug}`")
    if drifted:
        raise Drifted(f"{slug}: {len(drifted)} concept(s) disagree with the log ({', '.join(drifted[:5])}); "
                      f"mastery is stale, so no graduation is offered; run `{H.PROG} rebuild {slug}`")
    out = {"passed": [], "suspect": [], "not retained": [], "not breadth-tested": [], "drilled solo": []}
    broken = suspects(cfg, slug, state, rows)
    for cid, c in state["concepts"].items():
        if L.badge(c) != "mastered":
            continue
        if cid in broken:
            out["suspect"].append(cid)
        elif len(c.get("correct_days", [])) < L.RETENTION_DAYS:
            out["not retained"].append(cid)
        elif not breadth_ok(c):
            out["not breadth-tested"].append(cid)
        elif not interference_ok(rows, cid):
            out["drilled solo"].append(cid)
        else:
            out["passed"].append(cid)
    return out


WHY = {"suspect": "a piece of it was answered wrong since you last got it right: answer the piece again",
       "not retained": f"correct on fewer than {L.RETENTION_DAYS} separate days",
       "not breadth-tested": f"fewer than {L.BREADTH_TYPES} question types at {int(L.BREADTH_RATE * 100)}%+ "
                             "(record --qtype)",
       "drilled solo": f"never answered unaided on a day when {L.INTERFERENCE_OTHERS}+ other concepts were also studied"}


def misconceptions(cfg, slug) -> int:
    state = L.load_state(cfg, slug)
    typed = Counter()
    for cid, c in state["concepts"].items():
        sigs = Counter(L.signature(e) for _i, e in L.open_errors(c))
        for s, k in sigs.items():
            if k >= 2:
                print(f"ACTIVE  {cid}: {s!r} x{k}")
        et = L.dominant_etype(c)
        if et:
            print(f"RECURRING {cid}: {et}; {L.REASK[et]}")
        typed.update(L.etype_of(e) for _i, e in L.open_errors(c) if L.etype_of(e))
    total = sum(typed.values())
    if total >= 3:
        top = max(typed.values())
        tied = sorted(k for k, v in typed.items() if v == top)
        if top / total >= 0.5 and len(tied) == 1:
            print(f"VERDICT {tied[0]} dominates ({top}/{total} open typed errors): {L.REASK[tied[0]]}")
        elif top / total >= 0.5:
            print(f"VERDICT split between {' and '.join(tied)} ({top}/{total} each):")
            for t in tied:
                print(f"  {t}: {L.REASK[t]}")
        else:
            print(f"no dominant error class ({total} open typed errors spread across {len(typed)} classes)")
    else:
        print(f"{total} open typed error(s): too few for a verdict (needs 3)")
    return L.log_verdict(cfg, slug)


def wilson(k: int, n: int) -> tuple:
    """The 95% range of the true rate behind k of n (Wilson score interval)."""
    z, p = 1.959964, k / n
    mid, half = p + z * z / (2 * n), z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5
    return max(0.0, (mid - half) / (1 + z * z / n)), min(1.0, (mid + half) / (1 + z * z / n))


def calibration(cfg, slug) -> int:
    L.need_topic(cfg, slug)
    rows, _p = L.history(cfg, slug)
    code = L.log_verdict(cfg, slug)
    acc: dict = {}
    days: Counter = Counter()
    rows = sorted(rows, key=lambda r: r["date"])
    for r, rep in zip(rows, L.repeats(rows)):
        f = L.facets(r)
        if not f["conf"] or f["assisted"] or f["massed"] or f["dialogue"] or f["taught"] or f["predicted"] or rep:
            continue
        days[r["date"]] += 1
        a = acc.setdefault(f["conf"], [0, 0])
        a[0] += 1
        a[1] += f["ok"]
    if not acc:
        print(f"{slug}: no confidence-rated unaided attempts yet: calibration NOT EVALUABLE")
        schedule_calibration(cfg, slug)
        return NOT_EVALUABLE
    total = sum(days.values())
    print(f"{slug}: {total} rated answer(s), first looks only, on {len(days)} day(s)")
    for lvl in L.CONFIDENCE:
        if lvl in acc:
            n, k = acc[lvl]
            print(f"  {lvl:5} {k}/{n} correct ({100 * k / n:.0f}%)")
    day, most = days.most_common(1)[0]
    if total >= 4 and most / total >= 0.5:
        print(f"note: {most} of {total} came from one day ({day}): the figure says as much about that session "
              "as about you")
    for lvl, bad, verdict in (("high", lambda r: r < CALIB_LINE, "OVERCONFIDENT: high-confidence answers are right "
                               "less than 80% of the time"),
                              ("low", lambda r: r > CALIB_LINE, "UNDERCONFIDENT: low-confidence answers are right more "
                               "than 80% of the time")):
        if lvl in acc and bad(acc[lvl][1] / acc[lvl][0]):
            n, k = acc[lvl]
            lo, hi = wilson(k, n)
            if n < CALIB_MIN:
                print(f"{lvl}: {n} answer(s), too few for a verdict (needs {CALIB_MIN})")
            elif lo <= CALIB_LINE <= hi:       # the count could still come from a rate on the other side
                print(f"{lvl}: {k}/{n} could be a true rate of {100 * lo:.0f}-{100 * hi:.0f}%, which includes "
                      f"{100 * CALIB_LINE:.0f}%: too few for a verdict")
            else:
                print(verdict)
    return max(code, schedule_calibration(cfg, slug))
