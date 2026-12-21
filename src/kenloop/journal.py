"""The session journal: what a study session was like, one row per session (sessions.jsonl).

`ken close TOPIC ...` is the one-minute close of a session: the learner names the three things that
matter from memory and the one still fuzzy, says how much they feel they learned (1-5, or in their own words), and the tutor
adds the counts it kept: minutes, chunks explained and how many ended with an act of the learner's,
the learner's questions (why/what-if against what-is), old ideas woven in, digressions.
`ken sessions` reads them back.

Nothing here is evidence: no credit, height or schedule reads the journal. It exists so two
things can be seen that the study log cannot show: whether the learner is doing the work (the
share of chunks closed by their act), and whether feeling they learned tracks what holds later (the
felt-vs-held gap: perceived learning beside the next recall of the same ideas).

Built only through the seams (commands, ledgers): the first module made to the module standard.
"""
from __future__ import annotations

import re

from .core import args as A
from .core import home as H
from .core import learn as L
from .core import ledger as LG
from .core.errors import NOT_EVALUABLE, OK, UsageError
from .journal_rows import COUNTS, LEDGER, check as _check, path as _path, read, rows  # noqa: F401  (journal.x, moved 313.m1)

def _perceived(value):
    """A number 1-5, or the learner's own words, kept as they said them: "a little better, some stuck"
    is better data than a number they were made to pick. Returns (number or None, words)."""
    if value is None:
        return None, ""
    v = str(value).strip()
    if not v:
        raise UsageError("--perceived is empty: give 1-5 or your own words")
    if re.fullmatch(r"[+-]?\d+(?:\.\d+)?", v):         # number-shaped: a number, so 1-5 or refused
        if not re.fullmatch(r"\d+", v) or int(v) not in range(1, 6):
            raise UsageError(f"--perceived {v!r}: a number must be a whole 1-5; or give your own words")
        return int(v), ""
    return None, v


def close(cfg, topic, three=(), fuzzy="", perceived=None, ideas=(), **counts) -> int:
    perceived, felt = _perceived(perceived)
    L.need_topic(cfg, topic)
    cons = L.load_state(cfg, topic)["concepts"]
    state = {"concepts": cons}
    ids = [L.resolve_concept(state, i) for i in ideas]
    three = [t.strip() for t in three if t.strip()]
    if len(three) > 3:
        raise UsageError("--three takes the three things that matter, at most three")
    if len(three) == 1 and re.search(r"\||;\s", three[0]):
        raise UsageError(f"--three {three[0]!r} holds a separator: the flag repeats, one per thing "
                         "(--three \"a\" --three \"b\" --three \"c\")")
    for k in COUNTS:
        if counts.get(k) is not None and counts[k] < 0:
            raise UsageError(f"--{k} {counts[k]} is negative")
    if counts.get("acts") is not None and counts.get("chunks") is not None and counts["acts"] > counts["chunks"]:
        raise UsageError(f"--acts {counts['acts']} is more than --chunks {counts['chunks']}: an act closes a chunk, "
                         "so there are at most as many acts as chunks")
    today = H.today().isoformat()
    if not (three or ids or fuzzy.strip()) and not any(r.get("date") == today for r in L.history(cfg, topic)[0]):
        raise UsageError(f"nothing happened in {topic} today to close: no answer, teaching or dialogue was "
                         "recorded, and no --three, --idea or --fuzzy was given")
    empty = not (three or ids or fuzzy.strip() or perceived is not None or felt
                 or any(counts.get(k) is not None for k in COUNTS))
    if empty and any(r["date"] == today for r in rows(cfg, topic)):
        raise UsageError(f"{topic} is already closed today, and this close carries nothing new: give --three, "
                         "--fuzzy, --idea, --perceived or a count, or leave the first close as it is")
    row = {"date": H.today().isoformat(), "topic": topic, "ideas": ids, "three": three,
           "fuzzy": fuzzy.strip(), "perceived": perceived, **({"felt": felt} if felt else {}),
           **{k: counts.get(k) for k in COUNTS}}
    H.one_line(row["fuzzy"], "--fuzzy")       # refused before the row is written, not after (a retry doubled it)
    LG.append(_path(cfg), row, _check)
    share = (f"; {row['acts']}/{row['chunks']} chunks closed by your act" if row["chunks"] else "")
    print(f"session closed: {topic}, {len(three)} thing(s) from memory{share}"
          + (f"; fuzzy: {row['fuzzy']} (it opens the next session)" if row["fuzzy"] else ""))
    if row["fuzzy"]:
        from . import session as SS
        SS.note(cfg, topic, f"fuzzy: {row['fuzzy']}")
    print(f"then the tutor's review: `{H.PROG} gaps {topic} --review`")
    from . import notes as N                # the lesson's notes join the one page to read them from
    why = N.rebuild_quietly(cfg)
    print(why or f"notes page refreshed: {(cfg.home / N.SITE / 'index.html').resolve().as_uri()}")
    print(f"printout: `{H.PROG} print {topic} --scaffold session` fills its ideas, close and next opener from this")
    return OK


def show(cfg, topic=None, n=10) -> int:
    rs, problems = read(cfg, topic)
    for p in problems:      # a damaged line is named, and the totals below are read without it
        print(f"NOT EVALUABLE row: {LEDGER}: {p}")
    code = NOT_EVALUABLE if problems else OK
    if not rs:
        print(f"no sessions closed yet{' in ' + topic if topic else ''} (`{H.PROG} close TOPIC ...` at the end of one)")
        return code
    for r in rs[-n:]:
        acts = f"{r['acts']}/{r['chunks']} acts" if r.get("chunks") else "acts not counted"
        print(f"{r['date']} {r['topic']}: {r.get('minutes') or '?'} min, {acts}, "
              f"questions why {r.get('why') if r.get('why') is not None else '?'} / "
              f"what {r.get('what') if r.get('what') is not None else '?'}, "
              + (f"felt: {r['felt']!r}" if r.get("felt") else f"felt {r.get('perceived') or '?'}/5")
              + (f", fuzzy: {r['fuzzy']}" if r.get("fuzzy") else ""))
    counted = [r for r in rs if r.get("chunks")]
    if counted:      # the denominator is printed: sessions whose chunks were counted, of all closed
        acts = sum(r["acts"] or 0 for r in counted)
        chunks = sum(r["chunks"] for r in counted)
        print(f"learner acts: {acts}/{chunks} chunks ({acts / chunks:.0%}) over {len(counted)} of {len(rs)} session(s) counted")
    else:
        print(f"learner acts: not counted in any of {len(rs)} session(s)")
    return code


GAPS = (("1 day", 1, 1), ("2-6 days", 2, 6), ("7-29 days", 7, 29), ("30+ days", 30, 10 ** 6))


def _cold_answers(cfg, t) -> tuple:
    """({concept: [(day, held)]}, {concept: the day first taught}, log problems) for one topic. A cold
    answer is the first look that day: not teaching, a guess before it, a dialogue or a check in a lesson."""
    rows, probs = L.history(cfg, t)
    rows = sorted(rows, key=lambda r: r["date"])
    answers, taught = {}, {}
    for r, rep in zip(rows, L.repeats(rows)):
        f = L.facets(r)
        if f["taught"]:
            taught.setdefault(r["concept"], r["date"])
        elif not (rep or f["predicted"] or f["dialogue"] or f["massed"]):
            answers.setdefault(r["concept"], []).append((r["date"], f["unaided_ok"]))
    return answers, taught, probs


def held_data(cfg, topic=None) -> dict:
    """Did the teaching hold? Each taught concept's first cold answer on a later day (no hint, not a guess,
    the first look that day), by how long after the first teaching it came and by the month it was taught;
    and the closes' felt score beside the next cold answer on the same ideas, wherever they live now."""
    if topic:
        L.need_topic(cfg, topic)
    known, read_ = L.topics(cfg), {}

    def after(t, cid, day):
        if t not in read_:
            read_[t] = _cold_answers(cfg, t)
        return next(((d, ok) for d, ok in read_[t][0].get(cid, []) if d > day), None)
    first = []
    for t in [topic] if topic else known:
        read_[t] = _cold_answers(cfg, t)
        for cid, day in read_[t][1].items():
            got = after(t, cid, day)
            first.append({"topic": t, "concept": cid, "taught": day, "held": got[1] if got else None,
                          "days": (H.iso_date(got[0]) - H.iso_date(day)).days if got else None})
    tested = [x for x in first if x["held"] is not None]

    def tally(xs):
        return {"held": sum(x["held"] for x in xs), "of": len(xs)}
    months = sorted({x["taught"][:7] for x in tested})
    sessions, problems = read(cfg, topic)
    answers: dict = {}
    for s in sorted(sessions, key=lambda s: s["date"]):      # one answer counts once, for the latest close before it
        if s.get("perceived") is None or s["topic"] not in known:
            continue
        for cid in s.get("ideas", []):
            t, c = L.locate(cfg, s["topic"], cid)      # an idea moved or renamed since keeps its answers
            got = after(t, c, s["date"]) if t in known else None
            if got:
                answers[(t, c, got[0])] = (s["perceived"], got[1])
    felt: dict = {}
    for score, ok in answers.values():
        felt.setdefault(score, []).append({"held": ok})
    unread = [f"{t}: {len(x[2])} log problem(s)" for t, x in read_.items() if x[2]]    # moved-to topics too
    return {"topic": topic, "taught": len(first), **tally(tested), "waiting": len(first) - len(tested),
            "by_gap": [{"gap": g, **tally([x for x in tested if lo <= x["days"] <= hi])} for g, lo, hi in GAPS],
            "by_month": [{"month": m, **tally([x for x in tested if x["taught"][:7] == m])} for m in months],
            "by_felt": [{"felt": k, **tally(v)} for k, v in sorted(felt.items())],
            "damaged": unread + [f"{LEDGER}: {p}" for p in problems], "code": NOT_EVALUABLE if unread or problems else OK}


def held_lines(d) -> list:
    where = f" in {d['topic']}" if d["topic"] else ""
    out = [f"NOT EVALUABLE in full: {p}" for p in d["damaged"]]
    if not d["of"]:
        return out + [f"{d['taught']} concept(s) taught{where}, none answered cold on a later day yet: "
                      "whether the teaching held is not measured"]
    out.append(f"first cold answer after teaching{where}: {d['held']} of {d['of']} held; {d['waiting']} taught and not "
               "asked yet")
    for label, key, name in (("by days since the teaching", "by_gap", "gap"), ("by month taught", "by_month", "month"),
                             ("by how much you felt you learned (1-5), next cold answer", "by_felt", "felt")):
        if d[key]:
            out.append(f"  {label}: " + "  ".join(f"{x[name]} " + (f"{x['held']}/{x['of']}" if x["of"] else "none")
                                                  for x in d[key]))
    out.append("held: right, unaided, first look that day. Counts, not causes: the topic, the depth and the wait "
               "change along with the method")
    return out


def held(cfg, topic=None, as_json=False) -> int:
    d = held_data(cfg, topic)
    if as_json:
        H.print_json(d)
    else:
        print("\n".join(held_lines(d)))
    return d["code"]


def doctor(cfg) -> list:
    """A damaged journal line is reported, never skipped."""
    return [("NOT EVALUABLE", f"{LEDGER}: {p}") for p in LG.read(_path(cfg), _check)[1]]


_COUNT_HELP = {"minutes": "how many minutes the session ran", "chunks": "how many teaching chunks",
               "acts": "how many chunks ended with an act of yours", "why": "how many why/what-if questions you asked",
               "what": "how many what-is questions you asked", "woven": "how many old ideas were woven in",
               "digressions": "how many digressions"}


def _count(flag):
    """A close count is a number. Passing the questions themselves is refused with a
    message that says what the flag counts, not argparse's bare 'invalid int value'."""
    import argparse

    def parse(v):
        try:
            n = int(v)
        except ValueError:
            raise argparse.ArgumentTypeError(
                f"takes a count ({_COUNT_HELP[flag]}), not text: --{flag} 3, not --{flag} {v[:30]!r}") from None
        if n < 0:
            raise argparse.ArgumentTypeError(f"a count is 0 or more, not {n}")
        return n
    return parse


def commands(groups) -> None:
    g = groups[""]
    a = g.add_parser("close", help="the one-minute close of a study session: three things from memory, the fuzzy "
                                   "one, how much you feel you learned, and the tutor's counts (sessions.jsonl)")
    a.add_argument("topic")
    a.add_argument("--three", action="append", default=[], help="one thing that matters, from memory (up to 3)")
    a.add_argument("--fuzzy", default="", help="the one thing still fuzzy: the next session opens on it")
    a.add_argument("--perceived", help="how much you feel you learned: 1-5, or in your own words")
    a.add_argument("--idea", action="append", default=[], dest="ideas", help="an idea covered (repeatable)")
    for k in COUNTS:
        a.add_argument(f"--{k}", type=_count(k), metavar="N", help=f"a count: {_COUNT_HELP[k]}")
    a.set_defaults(run=lambda cfg, ns: close(cfg, ns.topic, ns.three, ns.fuzzy, ns.perceived, ns.ideas,
                                             **{k: getattr(ns, k) for k in COUNTS}))
    b = g.add_parser("held", help="did the teaching hold: the first cold answer after it, by wait, month and how much "
                                  "you felt you learned")
    b.add_argument("topic", nargs="?")
    b.add_argument("--json", action="store_true", help="print the same view as JSON, for scripts and assistants")
    b.set_defaults(run=lambda cfg, ns: held(cfg, ns.topic, ns.json))
    b = g.add_parser("sessions", help="closed study sessions and the share of chunks you closed with an act")
    b.add_argument("topic", nargs="?")
    b.add_argument("--n", type=A.count, default=10, help="how many of the latest to show (1 or more)")
    b.set_defaults(run=lambda cfg, ns: show(cfg, ns.topic, ns.n))
