"""Curiosity: ungraded conversations, and the bridges from them into what you study (curiosity.jsonl).

Some sessions are not study. You pull a paper and pick it apart, break a problem down, or go back and
forth on something you are curious about. They are RECORDED, never graded: an entry has no score field,
places nothing and makes nothing due. It keeps what was explored, the questions it raised, the holes
found in a claim on the way (the tutor's own included) and the claim as adjusted, and one line you
write at the end: what stuck.

    ken explore new "TITLE" [--kind paper|problem|open] [--source S]... [--explored X]
                    [--question Q]... [--hole H]... [--adjusted A] [--file PATH]
    ken explore stuck ID "LINE"                 the what-stuck line, in your words (never scored)
    ken explore list [--json]                   every entry, its bridges, and how the bridges score

A BRIDGE links an entry to a concept you study, so the tutor can use your own conversation as the
example when it teaches that concept (learning rates and the logistic curve of a capabilities index).
Its gate is one sentence of STRUCTURAL mapping: what the two share underneath ("both fit a curve by
following the gradient of a loss"). A tutor that cannot write that sentence has a seductive detail,
not a bridge, and an interesting detail that is irrelevant to the lesson costs learning.

    ken explore bridge ID TOPIC/CONCEPT --mapping "..." --distance near|far [--by tutor|learner]
    ken explore used BID landed|extended|unused [--where session|printout] [--note N]
    ken explore bridges [TOPIC] [--all] [--json]  the live bridges, for the tutor's pass over a topic

The BRIDGE is scored, never you: unused (offered, did not connect), landed (your answer used the
mapping), extended (you took it further). A bridge fades 60 days after it was made or last landed;
a faded bridge is kept and shown with --all, never offered. Distance is recorded so the far, deep
connections can be told apart from the near ones when the scores come in.

    ken explore pair TOPIC/A TOPIC/B            pair two concepts and flip a coin for which one may be bridged
    ken explore pairs [--json]                  the outcomes: bridged vs control at 7 and 30 days, and transfer

The pair is the n = 1 experiment: within each pair one concept is bridged and the other is the
control, chosen by a coin, never by which bridge looks promising (that would decide the arms by the
outcome). A bridge on a pair's control concept is refused. The analysis reads recall at 7 and 30 days
and a far-transfer item from the topic's own record; `list` prints the smallest paired effect the
pairs so far could detect, so a null result says what it could not see.

Promotion is yours: a thread becomes an `ask` or a branch when you run that verb, never on its own.
The ledger is append-only and STRICT (a skipped bridge row would change what the outcome rows mean).
"""
from __future__ import annotations

import datetime as _dt
import math
import secrets

from . import links as LK
from .core import home as H
from .core import learn as L
from .core import ledger as LG
from .core.errors import NOT_EVALUABLE, OK, NotEvaluable, UsageError

LEDGER = "curiosity.jsonl"
KINDS = ("paper", "problem", "open")
DISTANCES = ("near", "far")
OUTCOMES = ("unused", "landed", "extended")
WHERE = ("session", "printout")
BY = ("tutor", "learner")
OPS = ("entry", "stuck", "bridge", "used", "pair")
FADE_DAYS = 60
# The paired effect (Cohen's d_z) a two-sided .05 paired t-test finds 80% of the time, for 2 to 20 pairs
# (noncentral t, rounded up). The normal formula is far too kind here: what it names for 3 pairs is found
# 35% of the time, for 10 pairs 70%.
MDE_T = (11.55, 3.27, 2.13, 1.69, 1.44, 1.28, 1.16, 1.07, 1.0, 0.94, 0.89, 0.85, 0.82, 0.78, 0.75, 0.73, 0.71, 0.68, 0.67)
Z_POWER = 1.959964 + 0.841621        # past the table: the normal value, corrected (within 0.002 of the t-test's)


def _path(cfg):
    return cfg.home / LEDGER


def _text(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _texts(v) -> bool:
    return isinstance(v, list) and all(_text(x) for x in v)


def _end(v) -> bool:
    return isinstance(v, str) and v.count("/") == 1 and all(v.split("/"))


def _check(r) -> None:
    H.iso_date(r["date"])
    op = r.get("op")
    if op not in OPS:
        raise ValueError(f"op {op!r}")
    if op == "entry":
        if not (isinstance(r.get("id"), int) and _text(r.get("title")) and r.get("kind") in KINDS
                and all(_texts(r.get(k)) for k in ("sources", "questions", "holes"))
                and all(isinstance(r.get(k), str) for k in ("explored", "adjusted", "file"))):
            raise ValueError("an entry needs id, title, kind, sources, explored, questions, holes, adjusted, file")
        if any(k in r for k in ("score", "result", "grade")):
            raise ValueError("an entry is never graded: no score, result or grade")
    elif op == "stuck":
        if not (isinstance(r.get("id"), int) and _text(r.get("text"))):
            raise ValueError("a what-stuck row needs the entry id and the line")
    elif op == "bridge":
        if not (isinstance(r.get("bid"), int) and isinstance(r.get("id"), int) and _end(r.get("end"))
                and _text(r.get("mapping")) and r.get("distance") in DISTANCES and r.get("by") in BY):
            raise ValueError("a bridge needs bid, entry id, a topic/concept end, mapping, distance and by")
    elif op == "used":
        if not (isinstance(r.get("bid"), int) and r.get("outcome") in OUTCOMES and r.get("where") in WHERE
                and isinstance(r.get("note"), str)):
            raise ValueError("a used row needs bid, outcome, where and note")
    elif not (isinstance(r.get("pid"), int) and _end(r.get("a")) and _end(r.get("b")) and r["a"] != r["b"]
              and r.get("bridged") in (r.get("a"), r.get("b"))):
        raise ValueError("a pair needs pid, two different ends and the bridged one")


def read(cfg) -> list:
    """Every row in file order. Strict: a damaged line raises NotEvaluable, and so does a number two rows
    share (two machines, then a merge): the rows that name it could mean either."""
    rows = LG.read(_path(cfg), _check)[0]
    for op, key in (("entry", "id"), ("bridge", "bid"), ("pair", "pid")):
        clash = LG.id_clashes([r for r in rows if r["op"] == op], key)
        if clash:
            raise NotEvaluable(f"{LEDGER}: {op} {clash[0]}")
    return rows


def _parse_end(cfg, ref: str) -> str:
    if ref.count("/") != 1 or not all(ref.split("/")):
        raise UsageError(f"{ref!r}: give a concept as topic/concept")
    t, c = ref.split("/")
    L.need_topic(cfg, t)
    return "/".join(LK.resolve(cfg, f"{t}/{L.resolve_concept(L.load_state(cfg, t), c)}"))


def _now(cfg, end: str, unread: list) -> tuple:
    """(a stored end under its current topic and id: renames and moves followed, never a near match; and
    whether it is gone). One that no longer resolves is returned as written. A record that cannot be read
    says nothing about where the concept is: not gone, and the reason goes on `unread`."""
    try:
        return "/".join(LK.resolve(cfg, end)), False
    except UsageError:
        return end, True
    except NotEvaluable as e:
        if (why := f"{end}: {e}") not in unread:
            unread.append(why)
        return end, False


def _age(day: str) -> int:
    return (H.today() - H.iso_date(day)).days


def state(cfg) -> dict:
    """Entries (with their what-stuck line), bridges (with outcomes, fade clock and state), pairs, the rows
    that name an entry or bridge the ledger does not hold (`orphans`), and why an end could not be looked
    up (`unread`)."""
    unread: list = []
    entries, bridges, pairs, orphans = {}, {}, [], []
    for r in read(cfg):
        op = r["op"]
        if op == "entry":
            entries[r["id"]] = {**r, "stuck": "", "bridges": []}
        elif op == "stuck":
            if r["id"] in entries:
                entries[r["id"]]["stuck"] = r["text"]
            else:
                orphans.append(f"a what-stuck line ({r['date']}) names entry {r['id']}, which does not exist")
        elif op == "bridge":
            bridges[r["bid"]] = {**r, "uses": [], "clock": r["date"]}
            if r["id"] in entries:
                entries[r["id"]]["bridges"].append(r["bid"])
        elif op == "used":
            b = bridges.get(r["bid"])
            if b is None:
                orphans.append(f"a used row ({r['date']}) names bridge {r['bid']}, which does not exist")
                continue
            b["uses"].append(r)
            if r["outcome"] != "unused":
                b["clock"] = max(b["clock"], r["date"])        # landing resets the fade
        elif op == "pair":
            pairs.append(r)
    for b in bridges.values():
        b["now"], b["gone"] = _now(cfg, b["end"], unread)
        b["faded"] = _age(b["clock"]) > FADE_DAYS
        b["last"] = b["uses"][-1]["outcome"] if b["uses"] else None
    for p in pairs:
        p["ra"], p["rb"], p["rbridged"] = (_now(cfg, p[k], unread)[0] for k in ("a", "b", "bridged"))
        p["gone"] = [p[k] for k in ("a", "b") if _now(cfg, p[k], unread)[1]]
    ends = [e for p in pairs for e in {p["ra"], p["rb"]}]
    for p in pairs:
        p["broken"] = _broken(p, ends, bridges)
    return {"entries": entries, "bridges": bridges, "pairs": pairs, "orphans": orphans, "unread": unread}


def _broken(p, ends, bridges) -> str:
    """Why a pair compares nothing, or "": the verbs refuse both cases, but two machines that each kept
    the rule can break it together when their ledgers merge."""
    control = p["rb"] if p["rbridged"] == p["ra"] else p["ra"]
    on = sorted(b["bid"] for b in bridges.values() if b["now"] == control)
    if on:
        return f"its control {control} has bridge {', '.join(map(str, on))}"
    twice = [e for e in (p["ra"], p["rb"]) if ends.count(e) > 1]
    return f"{', '.join(twice)} is in more than one pair" if twice else ""


def _live(b) -> bool:
    return not (b["faded"] or b["gone"])


def _control_pair(st, end: str):
    """The pair in which `end` is the control arm, or None."""
    for p in st["pairs"]:
        if end in (p["ra"], p["rb"]) and end != p["rbridged"]:
            return p
    return None


def _need_clean(cfg, ends=False) -> dict:
    """The state, or a refusal before anything is written. `ends`: the write is judged against where the
    bridges and pairs point now (a control arm may not be bridged), so every end must be readable."""
    try:
        st = state(cfg)
    except NotEvaluable as e:
        raise NotEvaluable(f"{LEDGER} cannot be read in full ({e}); nothing appended past the damage") from e
    if ends and st["unread"]:
        raise NotEvaluable(f"where a bridge or pair points cannot be read ({st['unread'][0]}); nothing recorded")
    return st


def _say_unread(st) -> int:
    for why in st["unread"]:
        print(f"NOT EVALUABLE {why}")
    return NOT_EVALUABLE if st["unread"] else OK


# --- writes --------------------------------------------------------------------------------

def new(cfg, title, kind="open", sources=(), explored="", questions=(), holes=(), adjusted="", file="", stuck_="") -> dict:
    for v, what in ((title, "the title"), (explored, "--explored"), (adjusted, "--adjusted"),
                    (file, "--file"), (stuck_, "--stuck"),
                    *((s, "--source") for s in sources), *((q, "--question") for q in questions),
                    *((h, "--hole") for h in holes)):
        H.one_line(v, what)
    if not title.strip():
        raise UsageError("an entry needs a title: what the conversation was about")
    if stuck_ and not stuck_.strip():             # refused before the entry is written: a retry doubled it
        raise UsageError("the what-stuck line is empty: leave --stuck out and write it later")
    if kind not in KINDS:
        raise UsageError(f"--kind is one of {', '.join(KINDS)}")
    if file and (file.startswith(("/", "~")) or ".." in file.split("/")):
        raise UsageError("--file is a path inside the study home (e.g. curiosity/2026-12-10-topic.md)")
    st = _need_clean(cfg)
    row = {"date": H.today().isoformat(), "op": "entry", "id": max(st["entries"], default=0) + 1,
           "title": title.strip(), "kind": kind, "sources": [s.strip() for s in sources if s.strip()],
           "explored": explored.strip(), "questions": [q.strip() for q in questions if q.strip()],
           "holes": [h.strip() for h in holes if h.strip()], "adjusted": adjusted.strip(), "file": file.strip()}
    return LG.append(_path(cfg), row, _check)


def stuck(cfg, eid: int, text: str) -> dict:
    H.one_line(text, "the what-stuck line")
    if not text.strip():
        raise UsageError("the what-stuck line is empty")
    st = _need_clean(cfg)
    if eid not in st["entries"]:
        raise UsageError(f"no curiosity entry {eid} (`{H.PROG} explore list`)")
    return LG.append(_path(cfg), {"date": H.today().isoformat(), "op": "stuck", "id": eid, "text": text.strip()},
                     _check)


def bridge(cfg, eid: int, ref: str, mapping: str, distance: str, by="tutor") -> dict:
    H.one_line(mapping, "--mapping")
    if not mapping.strip():
        raise UsageError('--mapping is the gate: one sentence of what the two share underneath, e.g. '
                         '"both fit a curve by following the gradient of a loss". No sentence, no bridge.')
    if distance not in DISTANCES:
        raise UsageError(f"--distance is one of {', '.join(DISTANCES)}")
    end = _parse_end(cfg, ref)
    st = _need_clean(cfg, ends=True)
    if eid not in st["entries"]:
        raise UsageError(f"no curiosity entry {eid} (`{H.PROG} explore list`)")
    ctl = _control_pair(st, end)
    if ctl:
        raise UsageError(f"{end} is the control arm of pair {ctl['pid']} (the coin bridged {ctl['rbridged']}): "
                         "a bridge here would erase the comparison")
    if any(b["id"] == eid and b["now"] == end and not b["faded"] for b in st["bridges"].values()):
        raise UsageError(f"entry {eid} already has a live bridge to {end}")
    row = {"date": H.today().isoformat(), "op": "bridge", "bid": max(st["bridges"], default=0) + 1, "id": eid,
           "end": end, "mapping": mapping.strip(), "distance": distance, "by": by}
    return LG.append(_path(cfg), row, _check)


def used(cfg, bid: int, outcome: str, where="session", note="") -> dict:
    H.one_line(note, "--note")
    if outcome not in OUTCOMES:
        raise UsageError(f"the outcome is one of {', '.join(OUTCOMES)}")
    st = _need_clean(cfg)
    b = st["bridges"].get(bid)
    if b is None:
        raise UsageError(f"no bridge {bid} (`{H.PROG} explore bridges --all`)")
    if b["faded"]:
        raise UsageError(f"bridge {bid} faded {b['clock']} + {FADE_DAYS} days: it is no longer offered; make a "
                         "new bridge if it came back")
    return LG.append(_path(cfg), {"date": H.today().isoformat(), "op": "used", "bid": bid, "outcome": outcome,
                                  "where": where, "note": note.strip()}, _check)


def pair(cfg, a_ref: str, b_ref: str, coin=None) -> dict:
    a, b = _parse_end(cfg, a_ref), _parse_end(cfg, b_ref)
    if a == b:
        raise UsageError("a pair is two different concepts")
    st = _need_clean(cfg, ends=True)
    taken = {e for p in st["pairs"] for e in (p["ra"], p["rb"])}
    if taken & {a, b}:
        raise UsageError(f"{', '.join(sorted(taken & {a, b}))} is already in a pair: one pair per concept")
    bridged_already = {x["now"] for x in st["bridges"].values()} & {a, b}
    if bridged_already:
        raise UsageError(f"{', '.join(sorted(bridged_already))} already has a bridge: pair concepts before any "
                         "bridge touches them, or the coin decides nothing")
    pick = (coin if coin is not None else secrets.randbelow(2))
    row = {"date": H.today().isoformat(), "op": "pair", "pid": len(st["pairs"]) + 1, "a": a, "b": b,
           "bridged": (a, b)[pick]}
    return LG.append(_path(cfg), row, _check)


# --- reads ---------------------------------------------------------------------------------

def mde(pairs: int):
    """The smallest paired effect (Cohen's d_z) this many COMPLETE pairs could detect at 80% power with a
    two-sided .05 paired t-test, or None below two pairs."""
    if pairs < 2:
        return None
    return MDE_T[pairs - 2] if pairs - 2 < len(MDE_T) else Z_POWER / math.sqrt(pairs) * (1 + 1.05 / pairs)


def score(st) -> dict:
    """How the bridges did, by distance: the last outcome of each bridge that was used."""
    out = {d: {"bridges": 0, "used": 0, **{o: 0 for o in OUTCOMES}} for d in DISTANCES}
    for b in st["bridges"].values():
        s = out[b["distance"]]
        s["bridges"] += 1
        if b["last"]:
            s["used"] += 1
            s[b["last"]] += 1
    return out


def _bridge_line(st, b) -> str:
    e = st["entries"].get(b["id"], {})
    uses = ", ".join(f"{u['outcome']} ({u['where']} {u['date']})" for u in b["uses"]) or "not used yet"
    return (f"  bridge {b['bid']} -> {b['now']} [{b['distance']}, by {b['by']}, {b['date']}"
            f"{', FADED' if b['faded'] else ''}{', CONCEPT GONE' if b['gone'] else ''}]: {b['mapping']}\n"
            f"      from entry {b['id']} \"{e.get('title', '?')}\""
            + (f"; what stuck: \"{e['stuck']}\"" if e.get("stuck") else "")
            + f"\n      used: {uses}")


def list_cmd(cfg, as_json=False) -> int:
    st = state(cfg)
    sc, n = score(st), len(st["pairs"])
    if as_json:
        H.print_json({"entries": list(st["entries"].values()), "bridges": list(st["bridges"].values()),
                      "pairs": st["pairs"], "score": sc, "pairs_mde": mde(n), "unread": st["unread"]})
        return NOT_EVALUABLE if st["unread"] else OK
    if not st["entries"]:
        print(f"no curiosity entries yet; `{H.PROG} explore new \"TITLE\"` records one (never graded)")
        return OK
    for e in st["entries"].values():
        print(f"{e['id']}. {e['date']} [{e['kind']}] {e['title']}")
        for s in e["sources"]:
            print(f"    source: {s}")
        if e["file"]:
            print(f"    file: {e['file']}")
        if e["holes"]:
            print(f"    holes found: {len(e['holes'])}" + (f"; adjusted: {e['adjusted']}" if e["adjusted"] else ""))
        if e["questions"]:
            print(f"    open threads: {len(e['questions'])}")
        print(f"    what stuck: {e['stuck']}" if e["stuck"] else
              f"    what stuck: (not written yet: `{H.PROG} explore stuck {e['id']} \"...\"`)")
        for bid in e["bridges"]:
            print(_bridge_line(st, st["bridges"][bid]))
    print("bridge score (the bridge is scored, never you):")
    for d in DISTANCES:
        s = sc[d]
        print(f"  {d}: {s['bridges']} bridge(s), {s['used']} used: "
              + ", ".join(f"{o} {s[o]}" for o in OUTCOMES))
    if n:
        m = mde(n)
        print(f"pairs: {n} (the n = 1 experiment; `{H.PROG} explore pairs` says how many are complete); "
              + (f"if every one completes they could detect a paired effect of d_z >= {m:.2f} (80% power, two-sided .05)"
                 if m else "two pairs are needed before any effect can be detected"))
    return _say_unread(st)


def bridges_cmd(cfg, topic=None, every=False, as_json=False) -> int:
    if topic:
        L.need_topic(cfg, topic)
    st = state(cfg)
    rows = [b for b in st["bridges"].values()
            if (topic is None or b["now"].split("/")[0] == topic) and (every or _live(b))]
    if as_json:
        H.print_json([{**b, "entry": st["entries"].get(b["id"], {}).get("title"),
                       "stuck": st["entries"].get(b["id"], {}).get("stuck", "")} for b in rows])
        for why in st["unread"]:             # the document is a list of bridges: the reason goes beside it
            H.warn(f"NOT EVALUABLE {why}")
        return NOT_EVALUABLE if st["unread"] else OK
    if not rows:
        print("no live bridges" + (f" into {topic}" if topic else "")
              + ("" if every else " (faded ones, and ones whose concept is gone: --all)"))
        return _say_unread(st)
    print("Use one after the concept's core explanation, never inside it, and only once it is encoded; "
          "ask, do not tell: where do the two match, and where does the mapping break?")
    for b in rows:
        print(_bridge_line(st, b))
    return _say_unread(st)


# --- the n = 1 experiment's outcomes ---------------------------------------------------------

HORIZONS = (7, 30)
WINDOW = {"d7": (7, 29), "d30": (30, 89), "transfer": (7, 89)}   # days after the anchor an answer may fall in
COLD = ("practice", "exam")           # a cold answer: no material open (learn is massed, open answers)
TRANSFER_QTYPE = "applied"            # the far-transfer item: a new problem in another setting
VALUE = {"ok": 1.0, "partial": 0.5, "miss": 0.0}


def _first(rows, cid, start, measure):
    """The value of the first cold, graded answer on `cid` inside the measure's window, or None. Cold
    means the first look at it that day, on a concept taught before that day. A right answer that was
    guessed or hinted is worth a partial. The transfer item is the applied one, and it is never also
    read as a recall: one answer fills one measure."""
    lo, hi = ((start + _dt.timedelta(days=d)).isoformat() for d in WINDOW[measure])
    rows = sorted((r for r in rows if r["concept"] == cid), key=lambda r: r["date"])
    taught = min((r["date"] for r in rows if r.get("mode") == "teach"), default=None)
    if taught is None:
        return None
    for r, rep in zip(rows, L.repeats(rows)):
        if (rep or not max(lo, taught) <= r["date"] <= hi or r["date"] == taught or not L.graded(r)
                or r.get("mode", "practice") not in COLD
                or (r.get("qtype") == TRANSFER_QTYPE) != (measure == "transfer")):
            continue
        f = L.facets(r)
        return min(VALUE[L.result_of(r)], VALUE["partial"]) if f["guess"] or f["assisted"] else VALUE[L.result_of(r)]
    return None


def outcomes(cfg, st=None) -> dict:
    """Per pair: the anchor (the day the bridged concept's bridge was first offered, whatever it scored:
    every offer counts, or the arms would be chosen by the outcome), then for each arm the first cold
    recall 7-29 and 30-89 days after it, and the first transfer item (`--qtype applied`) 7-89 days
    after it (WINDOW). An arm never taught has no value, so its pair is not compared;
    nor is a pair whose control was bridged or that shares a concept (`broken`).
    Summary per measure: complete pairs, the mean paired difference (bridged - control),
    wins/ties/losses, and the smallest effect that many pairs could detect."""
    st = st or state(cfg)
    first_use = {}
    for b in st["bridges"].values():
        if b["uses"]:
            d = b["uses"][0]["date"]
            first_use[b["now"]] = min(first_use.get(b["now"], d), d)
    logs, damaged, rows = {}, list(st["unread"]), []
    for p in st["pairs"]:
        bridged = p["rbridged"]
        control = p["rb"] if bridged == p["ra"] else p["ra"]
        anchor = first_use.get(bridged)
        row = {"pid": p["pid"], "bridged": bridged, "control": control, "anchor": anchor, "values": {},
               "broken": p["broken"]}
        if anchor and not p["broken"]:
            a0 = H.iso_date(anchor)
            for arm, end in (("bridged", bridged), ("control", control)):
                t, cid = end.split("/")
                if t not in logs:
                    try:
                        logs[t], probs = L.history(cfg, t)
                        if probs:        # the first cold answer may be the line that cannot be read
                            logs[t] = None
                            damaged.append(f"{t}: {len(probs)} log problem(s) (first: {probs[0]}); its answers are not used")
                    except (NotEvaluable, UsageError) as e:
                        logs[t] = None
                        damaged.append(f"{t}: {e}")
                if logs[t] is None:
                    continue
                for m in WINDOW:
                    row["values"][(arm, m)] = _first(logs[t], cid, a0, m)
        rows.append(row)
    summary = {}
    for m in [f"d{h}" for h in HORIZONS] + ["transfer"]:
        diffs = [r["values"][("bridged", m)] - r["values"][("control", m)] for r in rows
                 if r["values"].get(("bridged", m)) is not None and r["values"].get(("control", m)) is not None]
        summary[m] = {"n": len(diffs), "mean_diff": sum(diffs) / len(diffs) if diffs else None,
                      "wins": sum(d > 0 for d in diffs), "ties": sum(d == 0 for d in diffs),
                      "losses": sum(d < 0 for d in diffs), "mde": mde(len(diffs))}
    return {"pairs": rows, "summary": summary, "damaged": damaged}


def _fmt(v) -> str:
    return "-" if v is None else f"{v:g}"


def pairs_cmd(cfg, as_json=False) -> int:
    o = outcomes(cfg)
    code = NOT_EVALUABLE if o["damaged"] else OK
    if as_json:
        H.print_json({"pairs": [{**r, "values": {f"{a}:{m}": v for (a, m), v in r["values"].items()}}
                                for r in o["pairs"]], "summary": o["summary"], "damaged": o["damaged"]})
        return code
    if not o["pairs"]:
        print(f"no pairs yet; `{H.PROG} explore pair TOPIC/A TOPIC/B` starts one")
        return code
    for r in o["pairs"]:
        if r["broken"]:
            print(f"pair {r['pid']}: {r['bridged']} (bridged) vs {r['control']}: NOT COMPARED, {r['broken']}")
            continue
        if not r["anchor"]:
            print(f"pair {r['pid']}: {r['bridged']} (bridged) vs {r['control']}: not started (no bridge offered yet)")
            continue
        cells = "  ".join(f"{m} {_fmt(r['values'].get(('bridged', m)))}/{_fmt(r['values'].get(('control', m)))}"
                          for m in [f"d{h}" for h in HORIZONS] + ["transfer"])
        print(f"pair {r['pid']}: {r['bridged']} (bridged) vs {r['control']}, from {r['anchor']}: {cells}")
    print("bridged/control: 1 ok, 0.5 partial, 0 miss, - not measured (no unaided first look in the window, or "
          "never taught); a guessed or hinted ok counts 0.5; the transfer item is a cold answer "
          "recorded with --qtype applied. Grade these answers without looking at which arm is which.")
    for m, s in o["summary"].items():
        if not s["n"]:
            print(f"  {m}: no complete pair yet")
            continue
        print(f"  {m}: {s['n']} complete pair(s), mean difference {s['mean_diff']:+.2f} (bridged - control), "
              f"{s['wins']} better / {s['ties']} same / {s['losses']} worse; "
              + (f"could detect d_z >= {s['mde']:.2f}" if s["mde"] else "two pairs are needed to detect anything")
              + "; no verdict below the detectable effect")
    for d in o["damaged"]:
        print(f"NOT EVALUABLE {d}")
    return code


def board_lines(cfg) -> list:
    """The board's curiosity line, or nothing when there are no entries."""
    try:
        st = state(cfg)
    except NotEvaluable as e:
        return [f"NOT EVALUABLE curiosity: {e}"]
    unread = [f"NOT EVALUABLE curiosity: {why}" for why in st["unread"]]
    if not st["entries"]:
        return unread
    last = st["entries"][max(st["entries"])]
    live = sum(_live(b) for b in st["bridges"].values())
    unwritten = sum(not e["stuck"] for e in st["entries"].values())
    return [f"curiosity: {len(st['entries'])} entr{'y' if len(st['entries']) == 1 else 'ies'} (never graded), "
            f"latest {last['date']} \"{last['title']}\"; {live} live bridge(s)"
            + (f"; {unwritten} without a what-stuck line" if unwritten else ""), *unread]


def doctor(cfg) -> list:
    try:
        st = state(cfg)
    except NotEvaluable as e:
        return [("NOT EVALUABLE", f"{LEDGER}: {e}")]
    out = [("NOT EVALUABLE", f"{LEDGER}: {why}") for why in st["unread"]]
    out += [("FINDING", f"{LEDGER}: {o}") for o in st["orphans"]]
    for p in st["pairs"]:
        out += [("FINDING", f"{LEDGER}: pair {p['pid']} names {e}, which no longer resolves") for e in p["gone"]]
        if p["broken"]:
            out.append(("FINDING", f"{LEDGER}: pair {p['pid']} is not compared: {p['broken']}"))
    for b in st["bridges"].values():
        if b["id"] not in st["entries"]:
            out.append(("FINDING", f"{LEDGER}: bridge {b['bid']} names entry {b['id']}, which does not exist"))
        if b["gone"]:
            out.append(("FINDING", f"{LEDGER}: bridge {b['bid']} ends at {b['end']}, which no longer resolves"))
    return out


# --- commands ------------------------------------------------------------------------------

def _new(cfg, ns) -> int:
    r = new(cfg, ns.title, ns.kind, ns.source, ns.explored, ns.question, ns.hole, ns.adjusted, ns.file, ns.stuck)
    print(f"curiosity entry {r['id']}: {r['title']} (never graded)"
          + ("" if ns.stuck else f"; write what stuck with `{H.PROG} explore stuck {r['id']} \"...\"`"))
    if ns.stuck:
        stuck(cfg, r["id"], ns.stuck)
        print(f"what stuck: {ns.stuck.strip()}")
    return OK


def _stuck(cfg, ns) -> int:
    stuck(cfg, ns.id, ns.text)
    print(f"what stuck, entry {ns.id}: {ns.text.strip()}")
    return OK


def _bridge(cfg, ns) -> int:
    r = bridge(cfg, ns.id, ns.concept, ns.mapping, ns.distance, ns.by)
    print(f"bridge {r['bid']}: entry {r['id']} -> {r['end']} ({r['distance']}); offered when the tutor teaches "
          f"{r['end']}, fades after {FADE_DAYS} days unless it lands")
    return OK


def _used(cfg, ns) -> int:
    r = used(cfg, ns.bid, ns.outcome, ns.where, ns.note)
    print(f"bridge {r['bid']}: {r['outcome']} ({r['where']})"
          + ("; its fade clock restarts today" if r["outcome"] != "unused" else ""))
    return OK


def _pair(cfg, ns) -> int:
    r = pair(cfg, ns.a, ns.b)
    other = r["b"] if r["bridged"] == r["a"] else r["a"]
    n = len(state(cfg)["pairs"])
    m = mde(n)
    print(f"pair {r['pid']}: the coin bridged {r['bridged']}; {other} is the control (no bridge)")
    print(f"pairs so far: {n}; " + (f"if every one completes they could detect d_z >= {m:.2f}" if m
                                     else "two pairs are needed to detect anything"))
    return OK


def commands(groups) -> None:
    from .core import args as A
    c = groups[""].add_parser("explore", help="curiosity: ungraded conversations and the bridges from them into "
                                              "what you study (curiosity.jsonl)")
    cs = c.add_subparsers(dest="verb", required=True, parser_class=A.Parser)
    a = cs.add_parser("new", help="record a curiosity conversation: never graded, places nothing, nothing due")
    a.add_argument("title")
    a.add_argument("--kind", choices=KINDS, default="open", help="a paper picked apart, a problem broken down, or open")
    a.add_argument("--source", action="append", default=[], help="a url, doi or arXiv id (repeat)")
    a.add_argument("--explored", default="", help="what the conversation covered, one line")
    a.add_argument("--question", action="append", default=[], help="a question it raised, an open thread (repeat)")
    a.add_argument("--hole", action="append", default=[], help="a hole found in a claim, the tutor's own included (repeat)")
    a.add_argument("--adjusted", default="", help="the claim as it stands after the holes")
    a.add_argument("--file", default="", help="the entry's note, a path inside the study home")
    a.add_argument("--stuck", default="", help="the what-stuck line, if it is written already")
    a.set_defaults(run=_new)
    a = cs.add_parser("stuck", help="the what-stuck line of an entry, in the learner's words (never scored)")
    a.add_argument("id", type=int)
    a.add_argument("text")
    a.set_defaults(run=_stuck)
    a = cs.add_parser("bridge", help="link an entry to a studied concept; the gate is one sentence of structural mapping")
    a.add_argument("id", type=int, help="the curiosity entry")
    a.add_argument("concept", help="topic/concept")
    a.add_argument("--mapping", default="", help="what the two share underneath, one sentence (required)")
    a.add_argument("--distance", choices=DISTANCES, required=True, help="near: same field; far: another field")
    a.add_argument("--by", choices=BY, default="tutor")
    a.set_defaults(run=_bridge)
    a = cs.add_parser("used", help="score a bridge after offering it: unused, landed or extended (the bridge, never you)")
    a.add_argument("bid", type=int)
    a.add_argument("outcome", choices=OUTCOMES)
    a.add_argument("--where", choices=WHERE, default="session")
    a.add_argument("--note", default="")
    a.set_defaults(run=_used)
    a = cs.add_parser("pair", help="pair two concepts for the n = 1 experiment; a coin picks the one that may be bridged")
    a.add_argument("a", help="topic/concept")
    a.add_argument("b", help="topic/concept")
    a.set_defaults(run=_pair)
    a = cs.add_parser("pairs", help="the experiment's outcomes: recall at 7 and 30 days and a transfer item, "
                                    "bridged vs control, beside the smallest effect the pairs could detect")
    a.add_argument("--json", action="store_true")
    a.set_defaults(run=lambda cfg, ns: pairs_cmd(cfg, ns.json))
    a = cs.add_parser("list", help="every entry, its bridges and the bridge score")
    a.add_argument("--json", action="store_true")
    a.set_defaults(run=lambda cfg, ns: list_cmd(cfg, ns.json))
    a = cs.add_parser("bridges", help="the live bridges, for the tutor's pass over a topic")
    a.add_argument("topic", nargs="?")
    a.add_argument("--all", dest="every", action="store_true", help="faded bridges too")
    a.add_argument("--json", action="store_true")
    a.set_defaults(run=lambda cfg, ns: bridges_cmd(cfg, ns.topic, ns.every, ns.json))
