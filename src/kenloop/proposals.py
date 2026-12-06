"""Proposed starts: where the tutor proposed to start, its evidence, and what the learner said.

Asked "start where you think I should start, and I will agree or not", a tutor
reads the learner and proposes. That exchange is data about the tutor's read: a proposal the
learner corrects shows where the tutor's model of them is wrong. Learner notes held it as prose;
here each proposal is a row, and the verdict closes it.

    ken propose SLUG START --why "evidence"          # a rung number or a concept; pending until decided
    ken propose SLUG --verdict agree|corrected [--chose X] [--said "their words"]
    ken proposals [SLUG]                             # every proposal, and how often the learner agreed

`ken session` shows the tutor's record before it proposes again. Nothing here is evidence about
the learner: no credit, height or schedule reads it. Built through the seams only (commands,
ledgers, doctor), like tutor gaps.
"""
from __future__ import annotations

from .core import home as H
from .core import learn as L
from .core import ledger as LG
from .core.errors import NOT_EVALUABLE, OK, UsageError

LEDGER = "proposals.jsonl"
VERDICTS = ("agree", "corrected")


def _path(cfg):
    return cfg.home / LEDGER


def _check(r) -> None:
    H.iso_date(r["date"])
    if not isinstance(r.get("topic"), str) or not r["topic"]:
        raise ValueError("a proposal row names its topic")
    if r.get("event") == "propose":
        if not all(isinstance(r.get(k), str) and r[k] for k in ("start", "why")):
            raise ValueError("a proposal needs a start and its evidence")
    elif r.get("event") == "verdict":
        if r.get("verdict") not in VERDICTS:
            raise ValueError(f"verdict {r.get('verdict')!r}")
        if r["verdict"] == "corrected" and not (isinstance(r.get("chose"), str) and r["chose"]):
            raise ValueError("a corrected proposal says what the learner chose")
    else:
        raise ValueError("a proposal row is propose or verdict")


def history(cfg) -> tuple:
    """([proposal with its verdict or None], damaged lines). A verdict closes the latest open
    proposal on its topic; a later proposal on the same topic supersedes an open one (it stays
    listed, undecided)."""
    good, damaged = LG.read(_path(cfg), _check)
    out, open_by_topic = [], {}
    for r in good:
        if r["event"] == "propose":
            p = {**r, "verdict": None}
            out.append(p)
            open_by_topic[r["topic"]] = p
        else:
            p = open_by_topic.pop(r["topic"], None)
            if p is not None:
                p.update(verdict=r["verdict"], chose=r.get("chose") or p["start"], said=r.get("said", ""),
                         decided=r["date"])
    return out, damaged


def _start(cfg, slug, start) -> str:
    """A rung number as given, or the concept resolved in the topic."""
    if start.isdigit():
        return f"rung {int(start)}"
    return L.resolve_concept(L.load_state(cfg, slug), start)


def propose(cfg, slug, start, why) -> int:
    L.need_topic(cfg, slug)
    if not why.strip():
        raise UsageError("--why is the evidence for the proposal: what you read in the learner")
    s = _start(cfg, slug, start)
    LG.append(_path(cfg), {"date": H.today().isoformat(), "event": "propose", "topic": slug, "start": s,
                           "why": why}, _check)
    print(f"proposed: start {slug} at {s}; when they answer, `{H.PROG} propose {slug} --verdict agree|corrected`")
    return OK


def verdict(cfg, slug, value, chose="", said="") -> int:
    L.need_topic(cfg, slug)
    rows, damaged = history(cfg)
    if damaged:
        raise UsageError(f"{LEDGER} has {len(damaged)} damaged line(s); fix them before deciding (`{H.PROG} doctor`)")
    pending = [p for p in rows if p["topic"] == slug and p["verdict"] is None]
    if not pending:
        raise UsageError(f"no open proposal on {slug}: `{H.PROG} propose {slug} START --why ...` first")
    if value == "corrected" and not chose:
        raise UsageError("--chose says where the learner chose to start instead")
    if value == "agree" and chose:
        raise UsageError("--chose goes with corrected: an agreed start is the proposal")
    row = {"date": H.today().isoformat(), "event": "verdict", "topic": slug, "verdict": value}
    if chose:
        row["chose"] = _start(cfg, slug, chose)
    if said:
        row["said"] = said
    LG.append(_path(cfg), row, _check)
    print(f"{slug}: proposal {pending[-1]['start']} {value}" + (f"; they chose {row['chose']}" if chose else ""))
    return OK


def record(cfg) -> tuple:
    """(decided, agreed, damaged): the tutor's read of this learner, over every topic."""
    rows, damaged = history(cfg)
    decided = [p for p in rows if p["verdict"]]
    return decided, sum(p["verdict"] == "agree" for p in decided), damaged


def summary_line(cfg, slug) -> str:
    """What `ken session` prints before the tutor proposes: the record, the last correction, and an
    open proposal here. No proposals yet reads as no record, never as a rate."""
    from .core.errors import NotEvaluable
    try:
        rows, damaged = history(cfg)
    except NotEvaluable:                  # strict: a damaged line is never read past
        damaged = ["strict ledger refused"]
    if damaged:
        return f"proposed starts: NOT EVALUABLE, damaged line(s) in {LEDGER}; see `{H.PROG} doctor`"
    decided = [p for p in rows if p["verdict"]]
    if not rows:
        return ""
    parts = [f"proposed starts (all topics): {sum(p['verdict'] == 'agree' for p in decided)} of {len(decided)} "
             "agreed" if decided else "proposed starts (all topics): none decided yet"]
    wrong = [p for p in decided if p["verdict"] == "corrected"]
    if wrong:
        w = wrong[-1]
        parts.append(f"last corrected: proposed {w['topic']} {w['start']}, they chose {w['chose']}"
                     + (f" ({w['said'][:80]})" if w.get("said") else ""))
    here = [p for p in rows if p["topic"] == slug and p["verdict"] is None]
    if here:
        parts.append(f"open here: {here[-1]['start']} (decide with `{H.PROG} propose {slug} --verdict ...`)")
    return "; ".join(parts)


def show(cfg, slug=None) -> int:
    if slug:
        L.need_topic(cfg, slug)
    rows, damaged = history(cfg)
    rows = [p for p in rows if not slug or p["topic"] == slug]
    if not rows:
        print("proposals: none yet" + (f" on {slug}" if slug else "")
              + f"; `{H.PROG} propose TOPIC START --why ...` records one")
    for p in rows:
        v = ("open" if not p["verdict"] else "agreed" if p["verdict"] == "agree" else f"corrected -> {p['chose']}")
        print(f"  {p['date']} {p['topic']}: {p['start']} [{v}] why: {p['why'][:100]}"
              + (f" | they said: {p['said'][:100]}" if p.get("said") else ""))
    decided = [p for p in rows if p["verdict"]]
    if decided:
        print(f"agreed {sum(p['verdict'] == 'agree' for p in decided)} of {len(decided)} decided"
              + (f"; {len(rows) - len(decided)} open" if len(rows) > len(decided) else ""))
    elif rows:
        print("agreement: UNMEASURED (no proposal decided yet)")
    if damaged:
        print(f"NOT EVALUABLE {len(damaged)} damaged line(s) in {LEDGER} (first: {damaged[0]}); the list above may be short")
        return NOT_EVALUABLE
    return OK


def doctor(cfg) -> list:
    """A damaged line is reported, never skipped (strict: the reader refuses the whole file)."""
    from .core.errors import NotEvaluable
    try:
        return [("NOT EVALUABLE", f"{LEDGER}: {p}") for p in LG.read(_path(cfg), _check)[1]]
    except NotEvaluable as e:
        return [("NOT EVALUABLE", str(e))]


def _propose(cfg, ns) -> int:
    if ns.verdict:
        if ns.start or ns.why:
            raise UsageError("--verdict closes the open proposal: give no START or --why with it")
        return verdict(cfg, ns.slug, ns.verdict, ns.chose, ns.said)
    if ns.chose or ns.said:
        raise UsageError("--chose and --said go with --verdict")
    if not ns.start:
        raise UsageError("a proposal names where to start: a rung number or a concept")
    return propose(cfg, ns.slug, ns.start, ns.why)


def commands(groups) -> None:
    g = groups[""]
    a = g.add_parser("propose", help="where the tutor proposes to start, with its evidence; --verdict records "
                                     "whether the learner agreed (proposals.jsonl; never evidence)")
    a.add_argument("slug")
    a.add_argument("start", nargs="?", help="a rung number or a concept")
    a.add_argument("--why", default="", help="the evidence: what you read in the learner")
    a.add_argument("--verdict", choices=VERDICTS)
    a.add_argument("--chose", default="", help="with corrected: where they chose to start")
    a.add_argument("--said", default="", help="their words, as said")
    a.set_defaults(run=_propose)
    a = g.add_parser("proposals", help="every proposed start and how often the learner agreed")
    a.add_argument("slug", nargs="?")
    a.set_defaults(run=lambda cfg, ns: show(cfg, ns.slug))
