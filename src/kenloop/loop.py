"""`next` and `doctor`: the loop as one decision, and the loop's health.

``next`` answers "what is the single most useful thing to do now?" by evaluating fixed rules
in order over the state study and the sidecars already keep. The first rule that fires wins.
``--all`` prints every rule's evaluation so the choice can be audited; a rule that cannot be
evaluated says so and why. Learning comes first; a closing deadline still outranks it.

    empty       nothing to work on                          -> plan a topic       (exit 2)
    integrity   a topic disagrees with its log, or fails validation -> rebuild / validate
    deadline    a strong role closes within deadline_days   -> tailor it, or mark it applied
    reviews     reviews are due (an exam soon first, then job demand) -> due
    continue    (off unless [next] continue_last) the topic you studied last -> session
    question    a dialogue left a question open, or a question has no rungs -> talk / ask
    graduation  a career topic's concept passed every gate  -> graduate --emit, paste under ## Held
    role        strong roles are waiting                    -> tailor the best
    fresh       a topic has banked, unstudied concepts      -> quiz --weak
    study       the study graph has a ready concept (its pieces, what comes before it and its
                ladder rungs below are climbed)              -> quiz it, or talk it through
    seed        the top unplanned demand bucket is big enough -> plan --from-gap
    score       roles are waiting to be scored              -> score the oldest
    fallback    nothing is ripe                             -> ask a question (discover, with targets)
"""
from __future__ import annotations

import os
import re
from datetime import date

from .career import ats
from .career import demand as DM
from .career import facts as F
from .career import graduate as G
from .career import jobs as J
from .career import roles as R
from .core import home as H
from .core import ledger as LG
from .core import branches as B
from .core import graph as SG
from .core import learn as L
from .core import marks as MK
from .core import onramp as O
from .core import questions as Q
from .core.errors import DRIFT, FINDINGS, NOT_EVALUABLE, OK, NotEvaluable, UsageError

EXAM_SOON_DAYS = 14

_ITEM = re.compile(r"^\s*([-*+]|\d+\.)\s")


_cl = H.cl


_KEYWORD_NOTE = ("; replace … with a word from the titles you want (`discover --intake` takes in every "
                 "posting that matches it, so it never runs without one)")


def _take_in(cfg) -> list:
    """A command that takes roles IN (a bare `discover --all` only lists them)."""
    if cfg.targets:
        return _cl("jobs", "discover", "--all", "--intake", "--keyword", "…")
    return _cl("jobs", "intake", "--company", "…", "--role", "…")


def _mastered_pct(cfg, t) -> float:
    cons = L.load_state(cfg, t)["concepts"]
    return sum(L.badge(c) == "mastered" for c in cons.values()) / len(cons) if cons else 0.0


#: rules about the job search; the interest lane switches them off
JOB_RULES = ("deadline", "graduation", "role", "seed", "score")


class _Ctx:
    """What every rule reads: the home, the filters, the day, the roles and the topics. The
    integrity rule narrows `tops` to the topics that load cleanly and sets `active` (the study
    rules' topics); the question rule reads the asks ledger once for the study rule."""

    def __init__(self, cfg, lane, topic):
        self.cfg, self.lane, self.topic = cfg, lane, topic
        self.today = H.today()
        self.roles, self.damaged = R.scan(cfg)
        self.tops = L.topics(cfg)
        self.active = []
        self.events, self.ask_probs = [], []
        self.out = []
        try:
            self.upskill, self.stale = DM.load(cfg)
            self.up_err = ""
        except NotEvaluable as e:
            self.upskill, self.stale, self.up_err = None, False, str(e)
        self.bucket_demand = {b["name"]: b["demand"] for b in (self.upskill or {}).get("buckets", [])}

    def add(self, rule, status, detail, argv=None, reason="", complete=True):
        self.out.append({"rule": rule, "status": status, "detail": detail, "argv": argv or [], "reason": reason,
                         "argv_complete": complete})


def _rule_empty(c) -> None:
    cfg = c.cfg
    roles = c.roles
    tops = c.tops
    add = c.add
    # empty
    asked = any(e["event"] == "ask" for e in Q.read(cfg)[0])
    if asked and not roles and not tops:
        add("empty", "not fired", "no topics or roles yet, but a question is open")
    elif not roles and not tops and cfg.targets:
        add("empty", "fired", "no topics and no roles", _take_in(cfg),
            "NOT EVALUABLE: nothing to work on yet (0 topic(s), 0 role(s))" + _KEYWORD_NOTE, complete=False)
    elif not roles and not tops:
        add("empty", "fired", "no topics and no roles", _cl("plan", "…"),
            "NOT EVALUABLE: nothing to work on yet (0 topic(s), 0 role(s)); plan a topic you want to understand, "
            "or take roles in with `jobs intake`", complete=False)
    else:
        add("empty", "not fired", f"{len(tops)} topic(s), {len(roles)} role(s)")


def _rule_integrity(c) -> None:
    cfg = c.cfg
    lane = c.lane
    topic = c.topic
    damaged = c.damaged
    add = c.add
    tops = c.tops
    # integrity
    bad = []
    for t in tops:
        try:
            d, probs = L.audit(cfg, t)
            h, w = L.problems(cfg, t)
        except (NotEvaluable, UsageError) as e:
            bad.append((t, str(e), _cl("rebuild", t)))
            continue
        new = L.unsynced(cfg, t)
        if probs:
            bad.append((t, f"{len(probs)} unreadable log row(s)", _cl("rebuild", t, "--check")))
        elif new:
            bad.append((t, f"{len(new)} syllabus line(s) not synced", _cl("sync", t)))
        elif d:
            bad.append((t, f"{len(d)} concept(s) drifted from the log", _cl("rebuild", t)))
        elif h:
            bad.append((t, f"{len(h)} validation failure(s)", _cl("validate", t)))
    broken = {t for t, _w, _a in bad}
    tops = [t for t in tops if t not in broken]      # later rules read only topics that load cleanly
    # a passed cert topic is complete: no reviews, on-ramp, questions or study are suggested for it
    # (graduation still reads it: what it proved may still go to facts.md). Named commands still work.
    # One set to keep studying stays: the exam is done, the material is not.
    active = [t for t in tops if not L.off_schedule(cfg, t) and (lane is None or L.lane_of(cfg, t) == lane)
              and (topic is None or t == topic)]
    if damaged:
        bad.append(("roles", f"{len(damaged)} damaged role file(s): {damaged[0]}", _cl("doctor")))
    if bad:
        t, why, argv = bad[0]
        add("integrity", "fired", f"{len(bad)} integrity problem(s)", argv, f"{t}: {why}")
    else:
        add("integrity", "not fired", "every topic matches its log and validates")
    c.tops = tops
    c.active = active


def _rule_reviews(c) -> None:
    cfg = c.cfg
    today = c.today
    active = c.active
    stale = c.stale
    bucket_demand = c.bucket_demand
    add = c.add
    # reviews
    wanted = []
    for t in active:
        conf = L.load_config(cfg, t)
        n_due = len(L.due_list(cfg, t, today))
        if not n_due:
            continue
        ex = L.exam_date(conf)
        demand = bucket_demand.get(conf.get("origin", ""), 0) if L.has_outlet(conf, "career") else 0
        if ex and 0 < (ex - today).days <= EXAM_SOON_DAYS:
            rank, why = 0, f"; exam in {(ex - today).days} day(s)"
        elif demand > 0:
            rank, why = 1, f"; bucket demand {demand}" + (" (upskill.json is stale; re-run jobs upskill)" if stale else "")
        else:
            rank, why = 2, ""
        reteach = sum(1 for _cid, x in L.due_list(cfg, t, today) if x.get("reteach"))
        wanted.append((rank, -n_due, _mastered_pct(cfg, t), t, why, reteach))
    if wanted:
        _r, nd, _p, t, why, reteach = sorted(wanted)[0]
        add("reviews", "fired", f"{len(wanted)} topic(s) with reviews due", _cl("due", t),
            f"{-nd} review(s) due in {t} (~{-2 * nd} min){why}"
            + (f"; {reteach} of them missed last time: teach those again before asking them cold (`due` marks "
               "them RE-TEACH FIRST)" if reteach else ""))
    else:
        add("reviews", "not fired", "no reviews are due")


def _rule_recheck(c) -> None:
    """A passed topic is off the schedule, so the reviews rule never sees it; its recall still fades.
    The topic whose most concepts now read faded is offered for a re-check (grey is a number, not a
    category: a cert passed months ago is a foundation, not something known today)."""
    from .core import height as HT
    wanted = []
    for t in c.tops:
        p = L.off_schedule(c.cfg, t)
        if not p or (c.lane and L.lane_of(c.cfg, t) != c.lane) or (c.topic is not None and t != c.topic):
            continue
        try:
            gone = HT.faded(c.cfg, t)
        except NotEvaluable:
            continue
        if gone:
            n = sum(1 for x in L.load_state(c.cfg, t)["concepts"].values() if x.get("tested", x.get("attempts")))
            wanted.append((-len(gone), t, p, n))
    if wanted:
        k, t, p, n = sorted(wanted)[0]
        c.add("recheck", "fired", f"{len(wanted)} passed topic(s) with faded recall", _cl("due", t),
              f"{-k} of {n} concept(s) in {t} have faded since you passed it on {p} (predicted recall under 70%): "
              f"re-check them before you build on them (`{H.PROG} settings {t} --keep-studying on` puts the topic "
              "back on the schedule)")
    else:
        c.add("recheck", "not fired", "no passed topic reads faded")


def _rule_onramp(c) -> None:
    cfg = c.cfg
    active = c.active
    add = c.add
    # onramp: a fresh topic is placed before anything is graded; then the rung you are climbing is taught
    ramp = []
    for t in active:
        try:
            got = O.next_step(cfg, t)
        except (NotEvaluable, UsageError) as e:
            ramp.append(("", t, ["place", t], f"not evaluable: {e}"))
            continue
        if got:
            ramp.append((got[0][0], t, got[0], got[1]))
    if ramp:
        _k, t, argv, why = sorted(ramp, key=lambda x: (x[0] != "place", x[1]))[0]
        add("onramp", "fired", f"{len(ramp)} topic(s) on the on-ramp", _cl(*argv), why)
    else:
        add("onramp", "not fired", "no fresh scale waits for placement, and no climbing rung is untaught")


def _rule_question(c) -> None:
    cfg = c.cfg
    lane = c.lane
    topic = c.topic
    active = c.active
    add = c.add
    # an open question nothing has followed up: a dialogue's, else a question with no rungs yet
    opened = []
    for t in active:
        rows = [r for r in L.history(cfg, t)[0] if r.get("mode") == "dialogue"]
        cons = L.load_state(cfg, t)["concepts"]
        for i, r in enumerate(rows):
            for text in r.get("open", []):
                cid, q = L.open_target(cons, text, r["concept"])
                if not any(x["concept"] == cid and x["date"] > r["date"] for x in rows[i + 1:]):
                    opened.append((r["date"], t, cid, q))
    events, ask_probs = Q.read(cfg)
    rung_of = {e["ask"] for e in events if e["event"] == "rung"}
    bare = [e for e in events if e["event"] == "ask" and e["id"] not in rung_of
            and lane != "career" and topic is None]   # a question with no ladder yet is curiosity: the interest lane's
    if opened:
        day, t, cid, q = sorted(opened)[0]
        add("question", "fired", f"{len(opened)} open question(s) from dialogues", _cl("talk", t, cid),
            f"left open on {day}: {q}")
    elif bare:
        e = bare[0]
        add("question", "fired", f"{len(bare)} question(s) with no rungs yet", _cl("ask"),
            f"{e['id']} has no ladder yet: {e['question']}")
    elif ask_probs:
        add("question", "not evaluable", f"asks.jsonl cannot be read in full: {ask_probs[0]}")
    else:
        add("question", "not fired", "every open question has been followed up")
    c.events = events
    c.ask_probs = ask_probs


def _rule_fresh(c) -> None:
    cfg = c.cfg
    active = c.active
    add = c.add
    # fresh
    fresh = []
    for t in active:
        bank = L.load_bank(cfg, t)
        cons = L.load_state(cfg, t)["concepts"]
        n = sum(1 for cid, c in cons.items() if not L.studied(c) and bank.get(cid))
        if n:
            fresh.append((-n, t))
    if fresh:
        n, t = sorted(fresh)[0]
        add("fresh", "fired", f"{sum(-f for f, _t in fresh)} banked concept(s) never studied",
            _cl("quiz", t, "--weak", "--interactive"), f"{-n} unstudied concept(s) with questions in {t}")
    else:
        add("fresh", "not fired", "no topic has banked, unstudied concepts")


def _rule_study(c) -> None:
    cfg = c.cfg
    active = c.active
    events = c.events
    add = c.add
    # study: the frontier of the study graph (core/graph.py); a ladder rung you asked for first,
    # then a piece of a concept, then by rung. It never moves credit, only what is asked next.
    # [next] intent_rank (default off): at the same kind, an `understand` idea before a `pass` one.
    by_intent = bool((cfg.raw.get("next") or {}).get("intent_rank", False))
    ready, offers, offers_damaged = [], 0, []
    for t in active:
        try:
            cons = L.load_state(cfg, t)["concepts"]
            g = SG.build(cfg, t, events)
            bank = L.load_bank(cfg, t)
            cands, c_problems = B.candidates(cfg, t)
            offers += len(cands)
            if c_problems:
                offers_damaged.append(t)
        except (NotEvaluable, UsageError):
            continue
        for i, n in enumerate(SG.frontier(g)):
            if L.taught_today(cons.get(n.cid, {})):
                continue                    # taught today: its first cold recall is tomorrow, not now
            kind =0 if n.ladders else 1 if n.recall_missed else 2 if n.part_of in g.nodes else 3
            passing = by_intent and O.concept_setting(cfg, t, cons.get(n.cid, {}), "intent") == "pass"
            ready.append((kind, MK.RANK.get(n.mark, 2), passing, n.rung if n.rung is not None else 99, t, i, n,
                          bool(bank.get(n.cid))))
    if ready:
        kind, _m, _p, _r, t, _i, n, banked = sorted(ready, key=lambda x: x[:6])[0]
        how = (f"rung {n.ladders[0][1]} of {n.ladders[0][0]}, a question you asked" if kind == 0
               else f"a piece of {n.part_of} you missed when recalling it" if kind == 1
               else f"a piece of {n.part_of}" if kind == 2 else "ready: everything it rests on is climbed")
        if n.mark in ("problem", "fuzzy"):
            how += f"; you marked it {n.mark}"
        cc = L.load_state(cfg, t)["concepts"].get(n.cid, {})
        if not (cc.get("taught") or cc.get("attempts")):
            # never taught and never asked: it is taught first (ken-climb), never examined cold
            argv, note = _cl("dive", t, n.cid), " (not taught yet: go over it first, then `taught`)"
        elif banked:
            argv, note = _cl("quiz", t, "--concept", n.cid, "--interactive"), ""
        else:
            argv, note = _cl("talk", t, n.cid), " (no banked question: a dialogue first)"
        add("study", "fired", f"{len(ready)} concept(s) ready to study" + _offers_note(offers, offers_damaged),
            argv, f"{n.cid} in {t}: {how}{note}")
    else:
        add("study", "not fired", "nothing on the study graph is ready and unclimbed"
            + _offers_note(offers, offers_damaged))


def _offers_note(offers: int, damaged: list) -> str:
    """The branch offers waiting. A topic whose record is damaged may hide offers, so its count is
    a floor and says so, never a plain number (and never silence on zero)."""
    if damaged:
        return (f"; at least {offers} branch offer(s) waiting, NOT EVALUABLE in {', '.join(damaged)} "
                "(damaged record: `ken branch SLUG` names the line)")
    return f"; {offers} branch offer(s) waiting (`ken branch SLUG`)" if offers else ""


def _rule_fallback(c) -> None:
    cfg = c.cfg
    lane = c.lane
    topic = c.topic
    out = c.out
    add = c.add
    # fallback
    if topic is not None:
        for e in out:
            if e["rule"] in JOB_RULES:
                e.update(status="off", detail=f"focused on {topic}: job-search rules are off", argv=[], reason="")
        try:
            cons = L.load_state(cfg, topic)["concepts"]
        except (NotEvaluable, UsageError):
            cons = {}
        today = sorted(k for k, c in cons.items() if L.taught_today(c))
        why = (f"taught today: {', '.join(today)} (first cold recall {cons[today[0]]['due']}); nothing else is "
               f"ripe in {topic}: stop here, or go over another concept together" if today
               else f"nothing else is ripe in {topic}; go over a concept together")
        add("fallback", "fired", "fallback", _cl("talk", topic), why, complete=False)
    elif lane == "interest":
        for e in out:
            if e["rule"] in JOB_RULES:
                e.update(status="off", detail="interest lane: job-search rules are off", argv=[], reason="")
        add("fallback", "fired", "fallback", _cl("ask", "…"),
            "nothing is ripe in the interest lane; ask a question you want answered, and build its ladder",
            complete=False)
    elif cfg.targets:
        add("fallback", "fired", "fallback", _take_in(cfg), "nothing is ripe; look for roles" + _KEYWORD_NOTE, complete=False)
    else:
        add("fallback", "fired", "fallback", _cl("ask", "…"),
            "nothing is ripe; ask a question you want answered, and build its ladder", complete=False)


def _rule_continue(c) -> None:
    """Continuity (behind `[next] continue_last`, default off): with no focus and no
    filter, stay in the topic you studied last instead of letting the rules jump you elsewhere;
    switching topics has a real cost, and following your own interest keeps you studying."""
    on = bool((c.cfg.raw.get("next") or {}).get("continue_last", False))
    if not on:
        c.add("continue", "off", "[next] continue_last is off (set it in config.toml to try it)")
        return
    if c.lane is not None or c.topic is not None:
        c.add("continue", "off", "a lane or topic is already chosen")
        return
    last = []
    for t in c.active:
        rows = L.history(c.cfg, t)[0]
        if rows:
            last.append((max(r["date"] for r in rows), t))
    if not last:
        c.add("continue", "not fired", "no topic has a study row yet")
        return
    day, t = max(last)
    c.add("continue", "fired", f"you last studied {t} on {day}", _cl("session", t),
          f"pick up {t} where you left off ({day}); `{H.PROG} focus TOPIC` to pin somewhere else")


#: The rules seam: (name, function) in the order `next` evaluates them; the first that fires wins.
#: A module adds a rule by declaring `rules() -> [(name, fn, after)]` (kenloop/modules.py); its
#: function takes the same context and reports through `c.add`, and it never writes state.
#: The job-search rules (JOB_RULES) come in through that seam from kenloop.career.commands.
RULES = (("empty", _rule_empty), ("integrity", _rule_integrity), ("reviews", _rule_reviews),
         ("recheck", _rule_recheck), ("continue", _rule_continue), ("onramp", _rule_onramp),
         ("question", _rule_question), ("fresh", _rule_fresh), ("study", _rule_study),
         ("fallback", _rule_fallback))


def ordered_rules() -> list:
    from . import modules
    rules = list(RULES)
    for name, fn, after in modules.rules():
        at = next((i for i, (n, _f) in enumerate(rules) if n == after), None)
        if at is None or name in {n for n, _f in rules}:
            raise ValueError(f"module rule {name!r}: no rule {after!r} to follow, or the name is taken")
        rules.insert(at + 1, (name, fn))
    return rules


def evaluate(cfg, lane=None, topic=None) -> list:
    """[{rule, status: fired|not fired|not evaluable|off, detail, argv, reason}] for every rule. "off" is a
    rule a lane or topic filter switched off: it was not evaluated, which is not the same as not firing.
    `lane` (career | interest) limits the study rules to that lane's topics; the interest lane
    also switches the job-search rules off."""
    c = _Ctx(cfg, lane, topic)
    for name, fn in ordered_rules():
        if name in JOB_RULES and getattr(cfg, "career_error", ""):
            c.add(name, "off", f"job-search settings not read: {cfg.career_error}")
            continue
        fn(c)
    return c.out


def next_action(cfg, show_all=False, as_json=False, lane=None, topic=None, focus_label="", candidates=False) -> int:
    if topic is not None:
        L.need_topic(cfg, topic)
    evals = evaluate(cfg, lane, topic)
    pick = next(e for e in evals if e["status"] == "fired")
    code = NOT_EVALUABLE if pick["rule"] == "empty" else OK
    for e in evals:
        if e["rule"] in ("graduation", "question") and e["status"] == "not evaluable":
            H.warn(f"NOT EVALUABLE {e['detail']}")
            code = NOT_EVALUABLE
    if as_json:
        H.print_json({"rule": pick["rule"], "argv": pick["argv"], "argv_complete": pick["argv_complete"],
                      "reason": pick["reason"], "focus": focus_label or None, "evaluations": evals, "code": code})
        return code
    if show_all:
        for e in evals:
            mark = {"fired": "*", "not fired": " ", "not evaluable": "?", "off": "-"}[e["status"]]
            print(f"{mark} {e['rule']:<11} {e['status']:13} {e['detail']}")
    away = _away(cfg)
    if away:
        print(away)
    print(f"NEXT{' ' + lane if lane else ''}{' ' + topic if topic else ''}: "
          f"{' '.join(_q(a) for a in pick['argv'])}  — {pick['reason']}")
    if focus_label:
        print(f"  ({focus_label})")
    if candidates:      # two to four choices beat one or fifteen: the next rules that also fired
        alt = [e for e in evals if e["status"] == "fired" and e is not pick and e["rule"] != "fallback"][:2]
        for e in alt:
            print(f"  or: {' '.join(_q(a) for a in e['argv'])}  — {e['reason']}")
        if not alt:
            print("  or: nothing else is ripe")
    return code


def _away(cfg) -> str:
    """After a long gap, one line that says so: a returning learner should start small, and the
    record shows how long it has been."""
    last = ""
    for t in L.topics(cfg):
        try:
            last = max([last] + [r.get("date", "") for r in L.history(cfg, t)[0]])
        except (NotEvaluable, UsageError):
            continue
    if not last:
        return ""
    days = (H.today() - date.fromisoformat(last)).days
    if days < 45:
        return ""
    return f"welcome back: your last answer was {last}, {days // 30} month(s) ago. Start with the one below"


def _q(a: str) -> str:
    return f'"{a}"' if (" " in a or ":" in a) else a


ORPHAN = "no longer in syllabus.md"      # integrity.problems names a concept whose history lost its line


_LEVEL_CODE = {"FINDING": FINDINGS, "NOT EVALUABLE": NOT_EVALUABLE, "DRIFT": DRIFT, "hint": OK, "fixed": OK}
_VERDICT = {OK: "CLEAN", FINDINGS: "FINDINGS", NOT_EVALUABLE: "NOT EVALUABLE", DRIFT: "DRIFT"}


def doctor(cfg, fix=False, as_json=False, study=False) -> int:
    """Worst wins: 3 drift > 2 not evaluable > 1 findings > 0 clean. `fix` adds the .gitattributes
    lines a declared ledger is missing (the one repair doctor makes; it never removes a line)."""
    d = doctor_data(cfg, fix, study)
    if as_json:
        H.print_json(d)
    else:
        print("\n".join(doctor_lines(d)))
    return d["code"]


def doctor_lines(d) -> list:
    """The text view of ``doctor_data``: each item as `LEVEL text`, then what was checked and the verdict."""
    out = [f"{i['level']}{':' if i['level'] in ('hint', 'fixed') else ''} {i['text']}" for i in d["items"]]
    if d["checked"] is not None:
        c = d["checked"]
        out.append(f"checked {c['roles']} role(s) with a posting, {c['topics']} topic(s)" if c["roles"] is not None
                   else f"checked {c['topics']} topic(s)"
                   + ("; the job search was not checked (--study)" if c.get("study_only") else ""))
        out.append(d["verdict"])
    return out


#: Every kind of doctor item, and every subject field one carries: the contract `doctor --json`
#: documents (a test holds docs/commands.md to these), and `add` refuses anything outside it.
DOCTOR_KINDS = frozenset({
    "home-read-only", "gitattributes-missing", "gitattributes-fixed", "trail-topic-gone", "trail",
    "career-config", "role-damaged", "posting", "coverage", "coverage-never-checked", "coverage-mismatch",
    "coverage-stale", "posting-lost", "facts", "facts-wrap", "resume-missing", "resume-unreadable", "resume-claim",
    "facts-qualified", "facts-struck", "facts-hidden-qualifier", "facts-hidden-item", "facts-unclosed",
    "topic", "log-damaged", "unsynced", "history-unread", "drift", "log-shorter", "questions", "upskill",
    "newer-value", "newer-format", "format-unreadable", "empty-home"})
DOCTOR_FIELDS = frozenset({"topic", "role", "resume", "line", "path", "term", "claim", "roles", "lines",
                           "concepts", "rows", "problems", "format"})


def doctor_data(cfg, fix=False, study=False) -> dict:
    """What `ken doctor` found, as data: ``items`` in check order, each with ``level`` (FINDING, NOT
    EVALUABLE, DRIFT, hint, fixed), a stable ``kind`` and the ``text`` the text view prints, plus the
    subject fields the kind names; ``checked`` counts; ``verdict`` and its exit ``code``."""
    items: list = []

    def add(level, kind, text, **subject):
        if not (kind in DOCTOR_KINDS or kind.startswith("module:")) or not set(subject) <= DOCTOR_FIELDS:
            raise ValueError(f"doctor item {kind!r} {sorted(subject)} is outside DOCTOR_KINDS/DOCTOR_FIELDS")
        items.append({"level": level, "kind": kind, "text": text, **subject})

    code = OK
    if cfg.home.is_dir() and not os.access(cfg.home, os.W_OK | os.X_OK):
        add("NOT EVALUABLE", "home-read-only",
            f"{cfg.home} is read-only: nothing can be recorded, so no study command would work")
        code = NOT_EVALUABLE
    ga = cfg.home / ".gitattributes"
    if ga.exists():                  # a home kept in git: every declared ledger must merge line by line
        text = H.read_text(ga, ".gitattributes")
        have = set(text.splitlines())
        missing = [ln for ln in LG.gitattributes().splitlines() if ln not in have]
        if missing and fix:
            H.write_text(ga, text.rstrip("\n") + "\n" + "\n".join(missing) + "\n")
            add("fixed", "gitattributes-fixed", f"added {len(missing)} ledger line(s) to .gitattributes: {', '.join(missing)}",
                lines=missing)
            missing = []
        if missing:
            add("FINDING", "gitattributes-missing",
                f".gitattributes lacks {len(missing)} ledger line(s): {', '.join(missing)}; two "
                f"machines appending to those ledgers would conflict instead of merging. `{H.PROG} doctor --fix` adds them",
                lines=missing)
            code = max(code, FINDINGS)
    try:
        for s in MK.stack(cfg):
            if s["topic"] not in L.topics(cfg):
                add("FINDING", "trail-topic-gone", f"the trail goes through {s['topic']}, a topic that no longer exists; "
                    f"`{H.PROG} trail --back` steps past it", topic=s["topic"])
                code = max(code, FINDINGS)
    except NotEvaluable as e:
        add("NOT EVALUABLE", "trail", str(e))
        code = max(code, NOT_EVALUABLE)
    n_roles, stale = 0, []
    roles, damaged = R.scan(cfg)
    if study:                                  # `--study`: the job search is not looked at, and the verdict says so
        roles, damaged = [], []
    elif getattr(cfg, "career_error", ""):     # the job search's settings were not read: none of it is judged
        add("NOT EVALUABLE", "career-config", f"{cfg.career_error}; the job-search checks are skipped until it is fixed")
        code = max(code, NOT_EVALUABLE)
        roles, damaged = [], []
    for p in damaged:
        add("NOT EVALUABLE", "role-damaged", f"damaged role file: {p}", path=str(p))
        code = max(code, NOT_EVALUABLE)
    for s, m in roles:
        d = cfg.roles / s
        jd = d / "jd.txt"
        try:
            if not jd.exists() or not H.read_text(jd, "posting").strip():
                if (d / "coverage.json").exists():        # it had one when it was checked
                    add("FINDING", "posting-lost", f"{s}: checked once (coverage.json), but its jd.txt is "
                        f"{'empty' if jd.exists() else 'missing'}: the posting is lost, and the views count the role "
                        "without it", role=s)
                    code = max(code, FINDINGS)
                continue
        except NotEvaluable as e:
            add("NOT EVALUABLE", "posting", str(e), role=s)
            code = max(code, NOT_EVALUABLE)
            continue
        n_roles += 1
        try:
            cov = J.load_coverage(cfg, s)
        except NotEvaluable as e:
            add("NOT EVALUABLE", "coverage", str(e), role=s)
            code = max(code, NOT_EVALUABLE)
            continue
        if cov is None:
            add("FINDING", "coverage-never-checked", f"{s}: posting never checked (`{H.PROG} jobs check {s}`)", role=s)
            code = max(code, FINDINGS)
        elif m.get("coverage_pct") != int(f"{cov['pct']:.0f}"):
            add("FINDING", "coverage-mismatch",
                f"{s}: meta coverage {m.get('coverage_pct')} != coverage.json {cov['pct']}", role=s)
            code = max(code, FINDINGS)
        elif J.coverage_stale(cfg, s, cov):
            stale.append(s)                  # one finding for all of them, after the loop (it was 202 lines)
            code = max(code, FINDINGS)
    if stale:
        shown = ", ".join(stale[:5]) + (f" and {len(stale) - 5} more" if len(stale) > 5 else "")
        add("FINDING", "coverage-stale",
            f"coverage is stale for {len(stale)} role(s) (posting, resume, facts or lexicon changed): "
            f"{shown}; re-run `{H.PROG} jobs check <role>` for the ones you are pursuing", roles=stale)
    facts, facts_err = "", ""
    try:
        facts = "" if study else F.read(cfg)
    except NotEvaluable as e:
        facts_err = str(e)
    else:
        if not facts.strip() and not study:
            facts_err = (f"facts sheet {cfg.facts} is missing or empty: held-or-not cannot be judged, so no "
                         "resume claim can be checked (write facts.md with a ## Held section)")
    if facts_err:
        add("NOT EVALUABLE", "facts", facts_err)
        code = max(code, NOT_EVALUABLE)
    else:
        # a hint, not a finding: a wrap is often just a long sentence; it changes no exit code
        for no, before, after in F.held_wraps(facts):
            add("hint", "facts-wrap", f"facts.md line {no}: an item under ## Held wraps between {before!r} and {after!r}; a "
                f"term is matched on one line only, so a term split there is not held (join the line)", line=no)
    scanned = set()
    for s, m in roles:
        if not (cfg.roles / s / "jd.txt").exists():
            continue
        why = ""
        try:
            rp = J.resolve_resume(cfg, m, None)
        except NotEvaluable as e:
            rp, why = None, str(e)
        if rp is None:
            add("NOT EVALUABLE", "resume-missing", f"role {s}: " + (why + ", so its claims cannot be checked" if why else
                "no resume found (the role's own resume, [profile] resume, "
                "resumes/resume.md, .txt or .tex), so its claims cannot be checked"), role=s)
            code = max(code, NOT_EVALUABLE)
            continue
        if rp in scanned:
            continue
        scanned.add(rp)
        try:
            if facts_err:                # without facts only the disguised-word half can be judged
                found = [(sp.shown, "suspicious-characters", J.suspicion(sp, t)) for sp, t in J.resume_findings(cfg, rp)]
            else:                        # exactly what `jobs check-claims RESUME` would exit 1 on
                found = J.claim_report(cfg, ats.resume_text(rp), facts, ats.load_lexicon(cfg))[0]
        except (OSError, NotEvaluable) as e:
            add("NOT EVALUABLE", "resume-unreadable", f"resume {rp.name}: cannot be checked: {e}", resume=rp.name)
            code = max(code, NOT_EVALUABLE)
            continue
        for term, kind, ev in found:
            add("FINDING", "resume-claim", f"resume {rp.name}: {kind} {term}: {ev}", resume=rp.name, claim=kind, term=term)
            code = max(code, FINDINGS)
    if not facts_err:
        sheet = F.analyse(facts)
        for b in F.contradiction_blocks(facts):
            add("FINDING", "facts-qualified",
                f"facts.md line {b.line}: under ## Held but qualified (not held): {b.text[:80]}; {b.why}",
                line=b.line)
            code = max(code, FINDINGS)
        for no, t in sheet.struck:
            add("FINDING", "facts-struck", f"facts.md line {no}: struck through under ## Held (ignored, so not held): {t[:80]}; "
                "delete the line if you meant it", line=no)
            code = max(code, FINDINGS)
        seen_c = set()
        for hd in sheet.hidden:
            key = (hd.kind, hd.opened)
            if not hd.in_held or not hd.closed or key in seen_c:
                continue
            body = re.sub(r"^<!--\s*", "", hd.text)
            if hd.kind == "comment" and F.hidden_qualifier(body):
                seen_c.add(key)
                add("FINDING", "facts-hidden-qualifier", f"facts.md line {hd.line}: a comment under ## Held hides a qualifier "
                    f"({F.hidden_qualifier(body)!r}), so the line counts as held: {hd.text[:60]}; "
                    "put it in the visible text if it is true", line=hd.line)
                code = max(code, FINDINGS)
                continue
            if _ITEM.match(body):                  # a commented-out or fenced list item, not a note
                seen_c.add(key)
                add("FINDING", "facts-hidden-item",
                    f"facts.md line {hd.line}: a {hd.kind} (opened line {hd.opened}) hides text under "
                    f"## Held, so it counts as not held: {hd.text[:60]}; delete the {hd.kind} markers if you "
                    "meant it to count", line=hd.line)
                code = max(code, FINDINGS)
        for what, no in sheet.unclosed:
            add("FINDING", "facts-unclosed", f"facts.md line {no}: the {what} opened here never closes, so everything after it "
                "is hidden and counts as not held", line=no)
            code = max(code, FINDINGS)
    n_topics = 0
    for t in L.topics(cfg):
        n_topics += 1
        try:
            h, w = L.problems(cfg, t)
            dr, probs = L.audit(cfg, t)
        except (NotEvaluable, UsageError) as e:
            add("NOT EVALUABLE", "topic", f"{t}: {e}", topic=t)
            code = max(code, NOT_EVALUABLE)
            continue
        if probs:
            add("NOT EVALUABLE", "log-damaged", f"{t}: {len(probs)} log problem(s): {probs[0]}", topic=t, problems=len(probs))
            code = max(code, NOT_EVALUABLE)
        for x in h + [x for x in w if ORPHAN in x]:     # history a learner's answers rest on, now unread
            add("FINDING", "history-unread", x, topic=t)
            code = max(code, FINDINGS)
        new = L.unsynced(cfg, t)
        if new:
            add("NOT EVALUABLE", "unsynced", f"{t}: {len(new)} concept(s) in syllabus.md are not synced, so every "
                f"view leaves them out; `{H.PROG} sync {t}`", topic=t, concepts=len(new))
            code = max(code, NOT_EVALUABLE)
        if dr:
            add("DRIFT", "drift", f"{t}: {len(dr)} concept(s); `{H.PROG} rebuild {t} --check`", topic=t, concepts=len(dr))
            code = max(code, DRIFT)
        lost = L.lost_rows(cfg, t)
        if lost:                      # rows are only appended: fewer means rows were removed by hand
            add("DRIFT", "log-shorter", f"{t}: its log holds {lost} row(s) fewer than it once did (removed by hand?); "
                f"`{H.PROG} regrade` corrects an answer without removing it; if it was meant, "
                f"`{H.PROG} rebuild {t} --accept-shorter`", topic=t, rows=lost)
            code = max(code, DRIFT)
    for p in Q.read(cfg)[1]:
        add("NOT EVALUABLE", "questions", str(p))
        code = max(code, NOT_EVALUABLE)
    if facts and not facts_err:
        for w in G.held_vs_study(cfg, facts):
            H.warn(f"warn: {w}")
    if roles:                         # the job search's demand file: only a home with roles has one to read
        try:
            _d, stale = DM.load(cfg)
            if stale:
                H.warn(f"warn: {cfg.upskill.name} is stale; re-run `{H.PROG} jobs upskill`")
        except NotEvaluable as e:
            if cfg.upskill.exists():  # there but unreadable: jobs gaps and next's seed rule cannot run
                add("NOT EVALUABLE", "upskill", str(e))
                code = max(code, NOT_EVALUABLE)
            else:                     # not measured yet: nothing is damaged
                H.warn(f"warn: {e}")
    from . import modules
    for name, check in modules.doctors():          # the doctor seam: each module checks its own data
        if study and name.startswith("kenloop.career."):
            continue
        try:
            found = check(cfg)
        except NotEvaluable as e:                    # a strict ledger refused: say which, check the rest
            found = [("NOT EVALUABLE", f"{name}: {e}")]
        for level, text in found:
            add(level, f"module:{name}", text)
            code = max(code, _LEVEL_CODE[level])
    for w in sorted(LG._NEWER_SAID):        # rows every read above kept but could not credit
        add("FINDING", "newer-value",
            f"{w}: a value this ken does not know (a newer ken's row?); kept, not read as evidence: upgrade ken")
        code = max(code, FINDINGS)
    newer_format = H.format_of(cfg.home)
    if newer_format is None:          # there, but no number: which ken wrote this home cannot be told
        add("NOT EVALUABLE", "format-unreadable", f"{cfg.home / H.FORMAT_FILE} does not hold a format number this "
            f"ken reads (a newer ken's?); left as it is: whether this ken reads all of the home cannot be told")
        code = max(code, NOT_EVALUABLE)
    elif newer_format > H.FORMAT:
        add("FINDING", "newer-format", f"this home was written by a newer ken (data format {newer_format}; this ken reads "
            f"{H.FORMAT}): what it does not know is not read; upgrade ken", format=newer_format)
        code = max(code, FINDINGS)
    if not n_roles and not n_topics and code == OK:
        what = (f"{len(roles)} role(s), none with a posting, and no topics" if roles else "0 topic(s), 0 role(s)")
        add("NOT EVALUABLE", "empty-home", f"nothing to check: {what} in {cfg.home}; "
            "a home with nothing in it is not a clean one")
        return {"items": items, "checked": None, "verdict": "NOT EVALUABLE", "code": NOT_EVALUABLE}
    return {"items": items, "checked": {"roles": n_roles if roles else None, "topics": n_topics,
                                        **({"study_only": True} if study else {})},
            "verdict": _VERDICT[code], "code": code}
