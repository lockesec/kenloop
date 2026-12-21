"""Read-only views over a topic: what to go over, a concept from the ground up, mastery, and
every topic at once. None of them writes the record; teaching is not retrieval.

- dive: the reverse of a quiz. With no concept, what is most worth going over; with one, the
  material for going over it together, answers open: your misses, the banked questions with
  their answers and sources, and the look-alikes to contrast. A check afterwards is
  `record ... --mode learn`, which earns no credit: the evidence is a spaced quiz later.
- foundations: a layered note per concept (from the ground up), scaffolded on request.
- mastery: badges per concept, beside calibration, reasoning per move and question types.
- board: every topic, its mastery and what is due.
"""
from __future__ import annotations

from collections import Counter

from . import height as HT
from . import home as H
from . import learn as L
from .errors import NOT_EVALUABLE, OK, NotEvaluable

ORDER = ("mastered", "good", "fair", "weak", "new")

FOUNDATIONS = """# Foundations: {name} ({cid})

A from-the-ground-up note for understanding, not for recall. Write it BEFORE teaching, from
sources read that day: it is the lesson's preparation. Mark what humanity knows (settled, frontier,
open) where it matters. After teaching, add what the learner said back.

## In one line
{desc}

## Foundation
- (the primitives: what it is, from zero)

## Mechanism
- (how it works, step by step)

## Where it stops
- (what is settled, what is still open, and the cases the idea does not cover)

## Connections
- (what it builds on, what builds on it, what it is often confused with)

## Their say-back
- (after teaching: what they said in their own words, and what it missed)

## Sources
- Read on (date): (each page or paper, and the claims it carries)
- From memory, not checked: (anything above that was not read that day; none is the goal)
"""


def _active(c) -> list:
    """Misconceptions seen twice or more: [(signature, count)], most frequent first."""
    sigs = Counter(L.signature(e) for _i, e in L.open_errors(c))
    return sorted(((s, k) for s, k in sigs.items() if k >= 2), key=lambda x: (-x[1], x[0]))


def _concepts(cfg, slug) -> dict:
    cons = L.load_state(cfg, slug)["concepts"]
    if not cons:
        raise NotEvaluable(f"{slug} has no concepts yet: add them to syllabus.md and run `{H.PROG} sync {slug}`")
    return cons


def dive(cfg, slug, concept=None, n=8) -> int:
    cons = _concepts(cfg, slug)
    if not concept:
        rows = []
        for cid, c in cons.items():
            cm, active = L.confident_misses(c), _active(c)
            no_floor = c.get("attempts", 0) > 0 and not c.get("correct_days")
            if cm > 0 or active or no_floor:
                rows.append((-cm, -bool(active), -no_floor, cid, c, active))
        print(f"dive: {slug}, worth going over (highest payoff first)")
        if not rows:
            print(f"  nothing flagged; pick any concept: `{H.PROG} dive {slug} CONCEPT`")
            return L.log_verdict(cfg, slug)
        for ncm, _a, nf, cid, c, active in sorted(rows)[:n]:
            print(f"  {L.badge(c):<8} {cid}: {c.get('name', cid)}")
            if ncm:
                print(f"           {-ncm} confident miss(es): you were sure and wrong; go over it first")
            if active:
                print(f"           recurring: {active[0][0]} (x{active[0][1]})")
            if nf:
                print("           never right unaided yet")
        print(f"  `{H.PROG} dive {slug} CONCEPT` for the material")
        return L.log_verdict(cfg, slug)
    cid = L.resolve_concept({"concepts": cons}, concept)
    c = cons[cid]
    print(f"dive: {slug} / {cid}: {c.get('name', cid)}  [{L.badge(c)}]")
    print(f"  {c.get('correct', 0)}/{c.get('attempts', 0)} correct, streak {c.get('streak', 0)}, "
          f"next review {c.get('due') or 'not scheduled'}")
    if c.get("status"):
        print(f"  what humanity knows: {c['status']}: {L.STATUSES[c['status']]}")
    if c.get("desc"):
        print(f"  {c['desc']}")
    if L.note_path(cfg, slug, cid).exists():
        print(f"  foundations note: `{H.PROG} foundations {slug} {cid}`")
    print("\n  What to fix (go over these first):")
    active, et, errs = _active(c), L.dominant_etype(c), L.open_errors(c)
    for sig, k in active[:3]:
        print(f"    recurring misconception (x{k}): {sig}")
    if et:
        print(f"    error class {et}: {L.REASK[et]}")
    if errs and not active:
        print(f"    open miss(es): {'; '.join(e[:70] for _i, e in errs[:3])}")
    if L.confident_misses(c):
        print("    a confident miss is on record: lead with the correction, then work it out again together")
    if not (active or et or errs or L.confident_misses(c)):
        print("    no recorded errors: one worked example, then contrast the look-alikes below")
    qs = L.load_bank(cfg, slug).get(cid, [])
    if qs:
        print(f"\n  Banked questions, answers open ({len(qs)}); go over them from the source:")
        for q in qs:
            print(f"    Q: {q['q']}")
            for key, label in (("a", "A"), ("why", "why"), ("ref", "ref")):
                if q.get(key):
                    print(f"       {label}: {q[key]}")
    else:
        print(f"\n  No banked questions: work from the syllabus resources, then `{H.PROG} bank {slug} {cid} ...`")
    cl = c.get("cluster")
    sibs = sorted(k for k, x in cons.items() if cl and x.get("cluster") == cl and k != cid)
    if sibs:
        print(f"\n  Look-alikes (cluster {cl}): draw the contrast")
        for s in sibs[:6]:
            print(f"    {s}: {cons[s].get('desc', '')[:80]}")
    print(f"\n  When it lands: `{H.PROG} record {slug} {cid} ok|partial|miss --mode learn` "
          "(no credit: the evidence is a spaced quiz next session)")
    return L.log_verdict(cfg, slug)


def foundations(cfg, slug, concept=None, scaffold=False) -> int:
    cons = _concepts(cfg, slug)
    if not concept:
        have = [cid for cid in sorted(cons) if L.note_path(cfg, slug, cid).exists()]
        lack = [cid for cid in sorted(cons) if cid not in have]
        print(f"foundations: {slug}, {len(have)}/{len(cons)} concept(s) have a note")
        for cid in have:
            print(f"  have  {cid}")
        for cid in lack[:12]:
            print(f"  none  {cid}")
        if len(lack) > 12:
            print(f"  ... and {len(lack) - 12} more")
        if lack:
            print(f"  scaffold one: `{H.PROG} foundations {slug} CONCEPT --scaffold`")
        return OK
    cid = L.resolve_concept({"concepts": cons}, concept)
    p = L.note_path(cfg, slug, cid)
    if p.exists():
        print(f"{p.relative_to(cfg.home).as_posix()}\n")
        print(H.read_text(p, "foundations note"), end="")
        return OK
    if not scaffold:
        print(f"no foundations note for {cid} yet; `{H.PROG} foundations {slug} {cid} --scaffold` writes one")
        return OK
    c = cons[cid]
    H.write_text(p, FOUNDATIONS.format(name=c.get("name", cid), cid=cid, desc=c.get("desc") or "(one line)"))
    print(f"wrote {p.relative_to(cfg.home).as_posix()}")
    return OK


def _counts(cons) -> Counter:
    return Counter(L.badge(c) for c in cons.values())


def _split_scope(cons) -> tuple:
    """(exam-scope, depth-scope) concepts. A depth-scope concept is studied for understanding
    under an exam topic; it never counts toward the exam's denominator."""
    exam = {k: c for k, c in cons.items() if c.get("scope", "exam") != "depth"}
    return exam, {k: c for k, c in cons.items() if k not in exam}


def _coverage(exam) -> dict:
    """Per domain: exam-scope concepts with any recorded attempt / all of them. A domain with
    none is UNMEASURED, never weak: absence is not a measurement."""
    by_dom: dict = {}
    for c in exam.values():
        d = by_dom.setdefault(c.get("domain", "") or "-", [0, 0])
        d[1] += 1
        d[0] += 1 if c.get("attempts", 0) else 0
    return {"answered": sum(v[0] for v in by_dom.values()), "total": len(exam),
            "domains": [{"domain": k, "answered": by_dom[k][0], "total": by_dom[k][1],
                         "unmeasured": not by_dom[k][0]} for k in sorted(by_dom)]}


def _coverage_lines(cov) -> list:
    out = [f"  exam coverage: {cov['answered']}/{cov['total']} exam-scope concept(s) have any recorded answer"]
    for d in cov["domains"]:
        out.append(f"    {d['domain']:<24} {d['answered']}/{d['total']}" + ("  UNMEASURED" if d["unmeasured"] else ""))
    return out


def _blind_spot(qt) -> str | None:
    """The question type clearly below all the others together: their 95% ranges do not meet. A lower
    count alone is noise at a handful of answers, so it names nothing."""
    from .reviews import wilson
    asked = {k: v for k, v in qt.items() if v[1]}
    if len(asked) < 2:
        return None
    k = min(asked, key=lambda x: asked[x][0] / asked[x][1])
    rest = [v for x, v in asked.items() if x != k]
    lo = wilson(sum(v[0] for v in rest), sum(v[1] for v in rest))[0]
    return k if wilson(asked[k][0], asked[k][1])[1] < lo else None


def mastery_data(cfg, slug) -> dict:
    """What `ken mastery` shows, as data (`--json` prints it; the text view renders it)."""
    cons = _concepts(cfg, slug)
    exam, depth = _split_scope(cons)
    counts = _counts(exam)
    bank = L.load_bank(cfg, slug)
    deeper: dict = {}                 # answers the tutor asked deeper than the line's setting
    for r in L.history(cfg, slug)[0]:
        if r.get("above_setting"):
            deeper[r["concept"]] = deeper.get(r["concept"], 0) + 1
    concepts = []
    rows = [(cid, c, "exam") for cid, c in exam.items()] + [(cid, c, "depth") for cid, c in depth.items()]
    for cid, c, scope in sorted(rows, key=lambda r: (r[2] == "depth", ORDER.index(L.badge(r[1])), r[0])):
        badge = L.badge(c)
        active = _active(c)
        r = HT.recall_now(cfg, slug, cid)[0] if not (c.get("reteach") or c.get("retaught")) else None
        concepts.append({
            "concept": cid, "scope": scope, "badge": badge,
            "correct": c.get("correct", 0), "attempts": c.get("attempts", 0),
            "recurring": {"note": active[0][0], "times": active[0][1]} if active else None,
            "last_miss": c["errors"][-1] if c.get("errors") and not active else None,
            "breadth_untested": badge == "mastered" and not L.breadth_ok(c),
            "same_day_repeats": c.get("repeats", 0),
            "asked_deeper": deeper.get(cid, 0),
            "unbanked_credit": badge in ("good", "mastered") and not bank.get(cid),
            "recall": ({"pct": HT.pct(r), "band": HT.band(r)} if r is not None and badge != "new" else None),
        })

    def total(field, a="attempts", b="correct"):
        agg: dict = {}
        for c in cons.values():
            for k, v in (c.get(field) or {}).items():
                x = agg.setdefault(k, [0, 0])
                x[0] += v.get(b, 0)
                x[1] += v.get(a, 0)
        return agg

    cal, rsn, qt = total("by_conf"), total("by_reasoning", "probed", "points"), total("by_type")
    means = {k: v[0] / v[1] for k, v in rsn.items() if v[1]}
    return {
        "topic": slug, "title": L.load_config(cfg, slug).get("title", slug),
        "exam_scope": len(exam), "depth_scope": len(depth),
        "counts": {k: counts[k] for k in ORDER},
        "coverage": _coverage(exam) if depth else None,
        "concepts": concepts,
        "calibration": {k: {"right": cal[k][0], "stated": cal[k][1]} for k in L.CONFIDENCE if k in cal},
        "reasoning": {k: {"mean": means[k], "n": rsn[k][1]} for k in L.REASONING_MOVES if k in means},
        "weakest_move": min(means, key=lambda k: (means[k], k)) if means else None,
        "by_type": {k: {"right": qt[k][0], "asked": qt[k][1]} for k in L.QTYPES if k in qt},
        "blind_spot": _blind_spot(qt),
        "log": (chk := L.log_check(cfg, slug)), "code": chk["code"],
    }


def mastery(cfg, slug, as_json=False) -> int:
    d = mastery_data(cfg, slug)
    if as_json:
        H.print_json(d)
    else:
        print("\n".join(mastery_lines(d)))
    L.warn_log(slug, d["log"])
    return d["code"]


def mastery_lines(d) -> list:
    """The text view of ``mastery_data``; its wording is pinned once, in test_cli_output."""
    out = []
    counts = d["counts"]
    out.append(f"{d['title']}: {counts['mastered']}/{d['exam_scope']} mastered   "
               + "  ".join(f"{k} {counts[k]}" for k in ORDER)
               + (f"   (+{d['depth_scope']} depth-scope concept(s), listed apart, not counted)" if d["depth_scope"] else ""))
    if d["coverage"]:
        out.extend(_coverage_lines(d["coverage"]))
    for c in d["concepts"]:
        depth = c["scope"] == "depth"
        line = f"  {('depth' if depth else c['badge']):<8} {c['concept']:<40} {c['correct']}/{c['attempts']}"
        if depth:
            line += f"  ({c['badge']})"
        if c["recurring"]:
            line += f"  recurring x{c['recurring']['times']}: {c['recurring']['note'][:44]}"
        elif c["last_miss"]:
            line += f"  last miss: {c['last_miss'][:44]}"
        if c["breadth_untested"]:
            line += "  (breadth not tested)"
        if c["same_day_repeats"]:
            line += f"  ({c['same_day_repeats']} same-day repeat(s): counted, no credit)"
        if c["asked_deeper"]:
            line += f"  ({c['asked_deeper']} answer(s) asked deeper than the line's depth setting: the tutor's call)"
        if c["unbanked_credit"]:
            line += "  (no banked question: the credit rests on answers graded off the record)"
        if c["recall"]:
            band = c["recall"]["band"]
            line += f"  recall now {c['recall']['pct']}% ({band})" + (": re-check it" if band == "faded" else "")
        out.append(line)
    if d["calibration"]:
        out.append("")
        out.append("  calibration (stated vs right): "
                   + "  ".join(f"{k} {v['right']}/{v['stated']}" for k, v in d["calibration"].items())
                   + f"; detail: `{H.PROG} calibration {d['topic']}`")
    if d["reasoning"]:
        out.append("  reasoning (dialogues, mean of 2): "
                   + "  ".join(f"{k} {v['mean']:.1f} (n={v['n']})" for k, v in d["reasoning"].items())
                   + f"; weakest: {d['weakest_move']}")
    if d["by_type"]:
        out.append("  by question type: " + "  ".join(f"{k} {v['right']}/{v['asked']}" for k, v in d["by_type"].items())
                   + (f"; blind spot: {d['blind_spot']}" if d["blind_spot"] else ""))
    return out


def board_data(cfg) -> dict:
    """Every topic's row: mastery, what is due, and the topics whose record cannot be read."""
    rows, damaged, code = [], [], OK
    for t in L.topics(cfg):
        try:
            state = L.load_state(cfg, t)
            cons = state["concepts"]
            conf = L.load_config(cfg, t)
            due = len(L.due_list(cfg, t))
        except NotEvaluable as e:
            damaged.append({"topic": t, "reason": str(e)})
            continue
        chk = L.log_check(cfg, t, state)
        code = max(code, chk["code"])
        exam, depth = _split_scope(cons)
        counts = _counts(exam)
        # graded dialogues never move the badges (quiz credit only), so a strong first day and a
        # struggling one read the same there; their reasoning is what tells them apart
        rm = [sum(m.values()) / len(m) for m in (L.reasoning_means(c) for c in cons.values()) if m]
        rows.append({
            "topic": t, "outlets": list(conf.get("outlets", [])),
            "mastered": counts["mastered"], "exam_scope": len(exam),
            "pct": round(100 * counts["mastered"] / len(exam)) if exam else 0,
            "due": due, "counts": {k: counts[k] for k in ORDER},
            "reasoning": {"mean": sum(rm) / len(rm), "n": len(rm)} if rm else None,
            "depth_scope": len(depth), "faded": len(HT.faded(cfg, t)),
            "passed": L.off_schedule(cfg, t) or None,
            "log": chk,
        })
    return {"topics": rows, "damaged": damaged,
            "code": max(code, NOT_EVALUABLE) if damaged else code}


def board_lines(d) -> list:
    """The text view of ``board_data``; its wording is pinned once, in test_cli_output."""
    if not d["topics"] and not d["damaged"]:
        return [f"no topics yet; `{H.PROG} plan SLUG` starts one"]
    out = [f"{'TOPIC':<24}{'OUTLETS':<14}{'MASTERED':<14}{'DUE':<6}BADGES"]
    for r in d["topics"]:
        kind = ",".join(r["outlets"]) or "curiosity"
        rm = r["reasoning"]
        out.append(f"{r['topic']:<24}{kind:<14}{r['mastered']}/{r['exam_scope']} ({r['pct']}%)".ljust(52)
                   + f"{r['due']:<6}" + " ".join(f"{k} {r['counts'][k]}" for k in ORDER)
                   + (f"  reasoning {rm['mean']:.1f}/2 on {rm['n']}" if rm else "")
                   + (f"  +{r['depth_scope']} depth" if r["depth_scope"] else "")
                   + (f"  faded {r['faded']} (re-check)" if r["faded"] else "")
                   + (f"  [passed {r['passed']}: off the schedule]" if r["passed"] else ""))
    out.extend(f"NOT EVALUABLE {x['topic']}: {x['reason']}" for x in d["damaged"])
    return out


def board(cfg, as_json=False, more=()) -> int:
    """`more`: the lines other modules add to the board (kenloop.modules.boards), passed in by the shell."""
    d = board_data(cfg)
    if any(x.startswith("NOT EVALUABLE") for x in more):
        d["code"] = max(d["code"], NOT_EVALUABLE)
    d["modules"] = list(more)
    if as_json:
        H.print_json(d)
    else:
        print("\n".join([*board_lines(d), *more]))
    for t in d["topics"]:
        L.warn_log(t["topic"], t["log"])
    return d["code"]
