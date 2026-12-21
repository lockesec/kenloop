"""Certs sidecar: a topic studied toward an exam. An exam date makes reviews land before it.

The core schedules with the date (topic.json `exam_date`, read during replay, so a date change
re-derives every schedule from the log); this sets, clears and shows it.

A passed exam is a credential, not a studied concept: `jobs graduate` only emits concepts that
passed the study gates, so without `passed` an earned cert had no route into facts.md but a
hand edit. `passed` records the date (topic.json `passed`) and prints the held line; like every
facts.md line, the owner pastes it - nothing here writes facts.md.
"""
from __future__ import annotations

from .core import fsrs
from .core import home as H
from .core import learn as L
from .core import ledger as LG
from .core import syllabus as SY
from .core.names import slugify
from .core.errors import NOT_EVALUABLE, OK, NotEvaluable, UsageError


def set_exam_date(cfg, slug, set_=None, clear=False) -> int:
    L.need_topic(cfg, slug)
    conf = L.load_config(cfg, slug)
    if set_:
        d = H.parse_day_arg(set_, "--set")
        if d <= H.today():
            raise UsageError(f"--set {set_} is not in the future")
        L.set_key(conf, "deadline", d.isoformat())
        conf["outlets"] = list(dict.fromkeys([*conf.get("outlets", []), "cert"]))
    elif clear:
        L.set_key(conf, "deadline", None)
        conf["outlets"] = [o for o in conf.get("outlets", []) if o != "cert"]
    else:
        return show_exam(cfg, slug)
    L.save_config(cfg, slug, conf)
    label = f"exam date {L.get_key(conf, 'deadline')}" if L.get_key(conf, "deadline") else "exam date cleared"
    probs = L.rederive(cfg, slug)
    if probs:
        print(f"{slug}: {label}{' and' if clear else ''} saved; schedules NOT re-derived: "
              f"{len(probs)} log problem(s), so the record cannot be read in full")
        return L.log_verdict(cfg, slug)
    print(f"{slug}: {label}; schedules re-derived from the log")
    return OK


def show_exam(cfg, slug) -> int:
    conf = L.load_config(cfg, slug)
    ex = L.exam_date(conf)
    if ex is None:
        print(f"{slug}: no exam date (set one with --set YYYY-MM-DD)")
        return L.log_verdict(cfg, slug)
    state = L.load_state(cfg, slug)
    cons = [(cid, c) for cid, c in state["concepts"].items() if c.get("scope", "exam") == "exam"]
    if not cons:
        raise NotEvaluable(f"{slug} has no exam-scope concepts: exam readiness cannot be judged")
    if ex < H.today():
        print(f"{slug}: {past_exam(slug, ex)}")
        return L.log_verdict(cfg, slug)
    print(f"{slug}: exam {ex} ({(ex - H.today()).days} days)")
    for cid, c in cons:
        if not c.get("stability"):
            print(f"  {cid}: " + ("no cold answer yet" if L.studied(c) else "not studied"))
            continue
        prev = fsrs.last_review(c)
        r = fsrs.retrievability(c["stability"], (ex - prev).days)
        flag = "  STRANDED (due after the exam)" if c["due"] >= ex.isoformat() else ""
        print(f"  {cid}: predicted recall at the exam {r:.2f}" + ("  LOW" if r < 0.7 else "") + flag)
    return L.log_verdict(cfg, slug)


def past_exam(slug, ex) -> str:
    return (f"the exam date {ex} has passed: sat it and passed, `{H.PROG} cert passed {slug} --on {ex}`; moved, "
            f"`{H.PROG} cert exam-date {slug} --set YYYY-MM-DD`; no date now, `--clear`")


EXAM_PASS = 85      # percent; below it, the misses are the next drill


def exam(cfg, slug, n=20) -> int:
    """A practice exam: n questions drawn across the exam-scope concepts, each domain in
    proportion to its size, or, when the `## Path` rungs carry `:: weight:N`, each rung by its share of
    the real exam (largest remainder); least recently seen first, rotating through the banked questions.
    Your assistant asks them all unaided, grades them, and records each
    with --mode exam."""
    cons = {cid: c for cid, c in L.load_state(cfg, slug)["concepts"].items() if c.get("scope", "exam") == "exam"}
    if not cons:
        print(f"NOT EVALUABLE {slug}: no exam-scope concepts, so there is no exam to sit; "
              f"study it with `{H.PROG} quiz {slug}` instead")
        return NOT_EVALUABLE
    weights = SY.path_weights(L.read_syllabus(cfg, slug))

    def part(c):
        return slugify(c.get("rung") or c.get("domain", "")) if weights else c.get("domain", "")
    every = len(cons)
    if weights:
        cons = {cid: c for cid, c in cons.items() if weights.get(part(c))}
        if not cons:
            raise NotEvaluable(f"{slug}: no rung with an exam weight has a concept, so there is nothing to draw from; "
                               "check the `:: weight:N` markers under ## Path")
    empty = sorted(set(k for k, w in weights.items() if w) - {part(c) for c in cons.values()})
    bank = L.load_bank(cfg, slug)
    short = ""
    if n > len(cons):
        per = -(-n // len(cons))
        short = (f"; {len(cons)} concept(s) for {n} question(s), so up to {per} on each: past its banked ones, "
                 "the tutor writes each a new question (fewer with `--n`)")
    by_dom: dict = {}
    for cid, c in cons.items():
        by_dom.setdefault(part(c), []).append((cid, c))
    share = {d: weights[d] if weights else len(v) for d, v in by_dom.items()}
    raw = {d: n * w / sum(share.values()) for d, w in share.items()}
    alloc = {d: int(r) for d, r in raw.items()}
    for d in sorted(raw, key=lambda d: (-(raw[d] - int(raw[d])), d))[:n - sum(alloc.values())]:
        alloc[d] += 1
    picks = []
    for d in sorted(by_dom):
        pool = sorted(by_dom[d], key=lambda kv: (kv[1].get("last_seen", ""), kv[0]))
        drawn: dict = {}
        for i in range(alloc[d]):
            cid, c = pool[i % len(pool)]
            qs = bank.get(cid, [])
            k = drawn[cid] = drawn.get(cid, -1) + 1        # this concept's k-th draw in the exam
            # each banked question once; past them, a fresh question, never a repeat
            picks.append((cid, c, qs[(c.get("attempts", 0) + k) % len(qs)] if k < len(qs) else None))
    depth = len(L.load_state(cfg, slug)["concepts"]) - every
    print(f"practice exam: {slug}, {len(picks)} question(s) across {len(by_dom)} domain(s); pass at {EXAM_PASS}%"
          + (f"; {depth} depth-scope concept(s) left out" if depth else "")
          + ("; drawn by the exam weights in ## Path" if weights else "")
          + (f"; {every - len(cons)} concept(s) on rungs with no exam weight left out" if every > len(cons) else "")
          + short)
    if empty:
        total = sum(weights.values())
        print(f"NOT COVERED: {100 * sum(weights[d] for d in empty) / total:.0f}% of the exam by weight is on rung(s) with "
              f"no concept yet ({', '.join(empty)}): the draw, and any score from it, leaves that part out")
    print("Ask every question unaided, grade them, give the score against the pass mark, then record each:")
    print(f"  {H.PROG} record {slug} CONCEPT ok|partial|miss --mode exam\n")
    for i, (cid, c, q) in enumerate(picks, 1):
        print(f"{i:>3}. [{c.get('domain', '')}] {c.get('name', cid)} ({cid})")
        print(f"       Q: {q['q']}" if q else
              f"       {'a new question (its banked ones are above)' if bank.get(cid) else 'no banked question'}: "
              f"write one from \"{c.get('desc', '')}\"")
    print(f"\nAt {EXAM_PASS}% or more the milestone is met; below it, the misses are the next drill "
          f"(`{H.PROG} quiz {slug} --weak`).")
    return L.log_verdict(cfg, slug)


# --- what `next` and `doctor` say about an exam --------------------------------------------------

PRACTICE_EVERY = 14     # days after a practice exam before `next` offers another
PRACTICE_READY = 0.5    # the share of exam concepts studied before a practice exam says much


def _rule_exam_date(c) -> None:
    """An exam date behind you steers nothing and hides that it is wrong: ask, first thing."""
    past = sorted((ex, t) for t in c.active if (ex := L.exam_date(L.load_config(c.cfg, t))) and ex < c.today)
    if past:
        ex, t = past[0]
        c.add("exam-date", "fired", f"{len(past)} exam date(s) in the past", H.cl("cert", "exam-date", t),
              f"{t}: {past_exam(t, ex)}")
    else:
        c.add("exam-date", "not fired", "no exam date is in the past")


def _rule_practice(c) -> None:
    """A topic you mean to pass, half of it studied, with banked questions and no practice exam in two
    weeks. It outranks reviews: an exam answer on a due concept is its review too, and without this
    the reviews of a busy topic keep the exam out of sight for good."""
    ready = []
    for t in c.active:
        conf = L.load_config(c.cfg, t)
        if not (conf.get("intent") == "pass" or "cert" in conf.get("outlets", [])):
            continue
        cons = {k: x for k, x in L.load_state(c.cfg, t)["concepts"].items() if x.get("scope", "exam") == "exam"}
        bank = L.load_bank(c.cfg, t)
        banked = sum(1 for k in cons if bank.get(k))
        seen = sum(1 for x in cons.values() if L.studied(x))
        if not cons or not banked or seen < PRACTICE_READY * len(cons):
            continue
        last = max((r["date"] for r in L.history(c.cfg, t)[0] if r.get("mode") == "exam"), default="")
        if last and (c.today - H.iso_date(last)).days < PRACTICE_EVERY:
            continue
        ex = L.exam_date(conf)
        ready.append((ex.isoformat() if ex else "9999", last, t, seen, len(cons), ex))
    if ready:
        _e, last, t, seen, n, ex = sorted(ready, key=lambda x: x[:3])[0]
        c.add("practice", "fired", f"{len(ready)} topic(s) ready for a practice exam", H.cl("cert", "exam", t),
              (f"last practice exam in {t}: {last}" if last else f"no practice exam yet in {t}")
              + f", {seen} of {n} exam concepts studied"
              + (f"; exam in {(ex - c.today).days} day(s)" if ex else
                 f"; no exam date set (`{H.PROG} cert exam-date {t} --set YYYY-MM-DD`)"))
    else:
        c.add("practice", "not fired", "no topic to pass is half studied, banked and without a recent practice exam")


def rules() -> list:
    return [("exam-date", _rule_exam_date, "deadline"), ("practice", _rule_practice, "exam-date")]


def doctor(cfg) -> list:
    """An exam date in the past on a topic not passed: the schedule and every countdown read it."""
    out = []
    for t in L.topics(cfg):
        try:
            conf = L.load_config(cfg, t)
        except NotEvaluable:
            continue                      # a damaged topic.json is the topic check's finding
        ex = L.exam_date(conf)
        if ex and ex < H.today() and not L.get_key(conf, "complete"):
            out.append(("FINDING", f"{t}: {past_exam(t, ex)}"))
    return out


CREDENTIAL_SUFFIX = "credential"


def credential_line(title: str, on: str) -> str:
    return f"- {title} ({CREDENTIAL_SUFFIX}, passed {on})"


def credential_block(slug: str, title: str, on: str) -> str:
    """The paste block, proved to read back as held (unqualified, title held) before it is returned."""
    from .career import facts as F
    line = credential_line(title, on)
    head = (f"<!-- paste the line below under `## Held` in facts.md: `{H.PROG} cert passed {slug} --emit` "
            f"@ {H.today()}: exam passed {on} -->")
    block = f"{head}\n{line}"
    sheet = "## Held\n" + block
    got = F.analyse(sheet)
    held = [b for b in got.blocks if b.held and not b.heading]
    if (got.unclosed or F.contradiction_blocks(sheet) or len(held) != 1 or held[0].qualified
            or not F.holds(title, sheet)):
        raise NotEvaluable(f"{slug}: the credential line for {H.comment_safe(title)!r} would not read back as held; "
                           "change the topic title, then run again")
    return block


def passed(cfg, slug, on=None, emit=False, clear=False) -> int:
    """Record that the exam was passed (default today) and print the credential line for facts.md.
    A passed topic is complete: `next` and an unnamed `due` leave it out. `--clear` puts it back."""
    L.need_topic(cfg, slug)
    conf = L.load_config(cfg, slug)
    if clear:
        if L.get_key(conf, "complete"):
            L.set_key(conf, "complete", None)
            L.save_config(cfg, slug, conf)
            print(f"{slug}: pass cleared; back on the schedule (a facts.md line you pasted stays until you remove it)"
                  + ("; keep studying stays set, so a later pass keeps it on the schedule too"
                     if conf.get("keep_studying") is True else ""))
        else:
            print(f"{slug}: no pass recorded; nothing to clear")
        return OK
    if not L.has_outlet(conf, "cert"):
        raise UsageError(f"{slug} is not studied toward an exam (no cert outlet); "
                         f"`{H.PROG} cert exam-date {slug} --set YYYY-MM-DD` makes it one")
    title = conf.get("title") or slug
    recorded = L.get_key(conf, "complete")
    if on is None and recorded:
        # Re-running (the plain form suggests `--emit`) restates the pass; only --on moves it.
        try:
            d = H.iso_date(recorded)
        except (TypeError, ValueError) as e:
            raise UsageError(f"{slug}: the recorded pass date {recorded!r} is not YYYY-MM-DD; "
                             f"set it with --on YYYY-MM-DD") from e
    elif on is None:
        d = H.today()
    else:
        d = H.parse_day_arg(on, "--on")
        if d > H.today():
            raise UsageError(f"--on {on} is in the future: record a pass once it has happened")
    block = credential_block(slug, title, d.isoformat())    # refuse before writing anything
    if L.get_key(conf, "complete") != d.isoformat():
        L.set_key(conf, "complete", d.isoformat())
        L.save_config(cfg, slug, conf)
    if emit:
        print(block)
        return OK
    print(f"{slug}: passed {d.isoformat()} recorded; complete and off the schedule "
          f"(`{H.PROG} due {slug}` still reviews it; `{H.PROG} cert passed {slug} --clear` puts it back)")
    print(f"  {credential_line(title, d.isoformat())}")
    cons = L.load_state(cfg, slug)["concepts"]
    tested = [c for c in cons.values() if c.get("tested", c.get("attempts"))]
    mastered = sum(L.badge(c) == "mastered" for c in cons.values())
    if not cons or 2 * mastered < len(cons):
        # the pass is the learner's word (an exam taken outside); the record is ken's. Both are shown.
        print(f"  your record here does not show it yet: {mastered}/{len(cons)} mastered, {len(tested)} ever tested. "
              f"The pass is recorded as you said it; the badges and `{H.PROG} lens` still read the record")
    print(f"paste `{H.PROG} cert passed {slug} --emit` under ## Held in facts.md yourself; nothing writes it for you")
    return OK


# ---- outside assessments ------------------------------------------------------
# A vendor's practice assessment is written by the people who write the exam, so it is the
# second rater for the tutor's own marks. It never moves concept credit: it says whether the
# tutor's picture of where the learner stands agrees with someone who does not share it.

LEDGER = "assessments.jsonl"
DISAGREE_POINTS = 30    # outside percent vs the record's percent; at least this far apart is named
MIN_ATTEMPTS = 3        # fewer answers in an area than this and the record has no percent to compare


def _check_assessment(r: dict) -> None:
    H.iso_date(r["date"])
    if not isinstance(r["source"], str) or not r["source"].strip():
        raise ValueError("an assessment names no source")
    if not r["areas"]:
        raise ValueError("an assessment has no areas")
    for a in r["areas"]:
        if not a["domains"] or not all(isinstance(d, str) and d for d in a["domains"]):
            raise ValueError("an area names no domain")
        if not isinstance(a["score"], int) or not 0 <= a["score"] <= 100:
            raise ValueError(f"area score {a['score']!r} is not a percent")
    if r.get("overall") is not None and not isinstance(r["overall"], int):
        raise ValueError("overall is not a whole number")
    if r.get("note") is not None and not isinstance(r["note"], str):
        raise ValueError("note is not text")


def _parse_area(spec: str, domains: set) -> dict:
    """DOMAIN[,DOMAIN...]=PERCENT. One vendor area may cover several syllabus domains."""
    if spec.count("=") > 1:
        raise UsageError(f"--area {spec!r}: one --area per vendor area (--area a=90 --area b=85); a comma joins "
                         "domains that share one score (--area a,b=90)")
    left, eq, right = spec.rpartition("=")
    if not eq or not left.strip():
        raise UsageError(f"--area {spec!r}: write DOMAIN=PERCENT (domains comma-separated)")
    try:
        score = int(right.strip().rstrip("%"))
    except ValueError as e:
        raise UsageError(f"--area {spec!r}: {right!r} is not a whole percent") from e
    if not 0 <= score <= 100:
        raise UsageError(f"--area {spec!r}: {score} is not 0-100")
    names = [d.strip() for d in left.split(",") if d.strip()]
    unknown = [d for d in names if d not in domains]
    if unknown:
        raise UsageError(f"--area {spec!r}: no such domain {', '.join(unknown)} (the topic's domains: "
                         f"{', '.join(sorted(domains))})")
    return {"domains": names, "score": score}


def _assessment(cfg, ns) -> int:
    if ns.area or ns.source:
        return record_assessment(cfg, ns.slug, ns.source, ns.area, ns.on, ns.overall, ns.note)
    orphan = [f for f, v in (("--overall", ns.overall), ("--on", ns.on), ("--note", ns.note)) if v is not None]
    if orphan:
        raise UsageError(f"{', '.join(orphan)} describe(s) an assessment being recorded: give --source and --area too "
                         "(with none of them, this shows the assessments)")
    return show_assessments(cfg, ns.slug)


def record_assessment(cfg, slug, source, areas, on=None, overall=None, note=None) -> int:
    L.need_topic(cfg, slug)
    if not (source or "").strip() or not areas:
        raise UsageError("recording an assessment needs --source and at least one --area DOMAIN=PERCENT")
    cons = L.load_state(cfg, slug)["concepts"]
    domains = {c.get("domain", "") for c in cons.values() if c.get("scope", "exam") == "exam"} - {""}
    if not domains:
        raise NotEvaluable(f"{slug} has no exam-scope concepts: an assessment has nothing to map onto")
    day = H.parse_day_arg(on, "--on") if on else H.today()
    if day > H.today():
        raise UsageError(f"--on {on} is in the future")
    if overall is not None and not 0 <= overall <= 100:
        raise UsageError(f"--overall {overall} is not 0-100")
    parsed = [_parse_area(a, domains) for a in areas]
    row = {"date": day.isoformat(), "source": source.strip(), "areas": parsed,
           **({"overall": overall} if overall is not None else {}),
           **({"note": note.strip()} if (note or "").strip() else {})}
    LG.append(L.tdir(cfg, slug) / LEDGER, row, _check_assessment)
    print(f"{slug}: assessment from {row['source']} on {row['date']} recorded ({len(parsed)} area(s)); "
          "it never moves credit")
    return show_assessments(cfg, slug)


def _exam_answers(cfg, slug) -> tuple:
    """({concept: (answers, right)}, log problems): the answers given as an exam would take them, the
    record's side of the comparison. Only a fresh look counts: a same-day repeat, a hint or a lookup,
    a read-through (learn), a dialogue, teaching and predictions are left out; a right guess counts as
    right, as it would on the exam (repeats and hinted answers raised the record)."""
    rows, problems = L.history(cfg, slug)
    rows = sorted(rows, key=lambda r: r["date"])
    out: dict = {}
    for r, rep in zip(rows, L.repeats(rows)):
        f = L.facets(r)
        if rep or f["assisted"] or f["massed"] or f["dialogue"] or f["taught"] or f["predicted"]:
            continue
        n, right = out.get(r["concept"], (0, 0))
        out[r["concept"]] = (n + 1, right + f["ok"])
    return out, problems


def show_assessments(cfg, slug) -> int:
    """The latest outside score per domain beside what the study record says about it."""
    L.need_topic(cfg, slug)
    rows, problems = LG.read(L.tdir(cfg, slug) / LEDGER, _check_assessment)
    for p in problems:
        print(f"NOT EVALUABLE row: {p}")
    if not rows:
        print(f"{slug}: no outside assessment recorded (`{H.PROG} cert assessment {slug} --source ... "
              f"--area DOMAIN=PERCENT`)")
        return NOT_EVALUABLE if problems else OK
    last = rows[-1]
    print(f"{slug}: outside assessment {last['source']} on {last['date']}"
          + (f", overall {last['overall']}%" if last.get("overall") is not None else "")
          + (f" ({len(rows)} on record)" if len(rows) > 1 else ""))
    if last.get("note"):
        print(f"  note: {last['note']}")
    cons = {k: c for k, c in L.load_state(cfg, slug)["concepts"].items() if c.get("scope", "exam") == "exam"}
    answers, damaged = _exam_answers(cfg, slug)
    if damaged:
        print(f"  the study log has {len(damaged)} damaged line(s): the record is read without them "
              f"(`{H.PROG} doctor`)")
    newer = len(L.newer_rows(cfg, slug))
    if newer:
        print(f"  {newer} log row(s) a newer ken wrote are not counted in the record: upgrade ken to read them")
    print(f"  {'AREA':<40} {'OUTSIDE':<8} {'RECORD':<25} VERDICT")
    for a in last["areas"]:
        mine = [k for k, c in cons.items() if c.get("domain") in a["domains"]]
        att = sum(answers.get(k, (0, 0))[0] for k in mine)
        right = sum(answers.get(k, (0, 0))[1] for k in mine)
        touched = sum(1 for k in mine if answers.get(k, (0, 0))[0])
        if att < MIN_ATTEMPTS:
            rec, verdict = f"{touched}/{len(mine)} touched, {att} ans", "UNMEASURED by the record"
        else:
            pct = round(100 * right / att)
            rec = f"{pct}% of {att} ({touched}/{len(mine)})"
            verdict = (("DISAGREE: outside higher" if a["score"] > pct else "DISAGREE: outside lower")
                       if abs(a["score"] - pct) >= DISAGREE_POINTS else "agree")
        print(f"  {','.join(a['domains']):<40} {str(a['score']) + '%':<8} {rec:<25} {verdict}")
    print("  the outside score is the second rater: where they disagree, trust neither until a "
          "practice exam at exam level settles it")
    return NOT_EVALUABLE if problems else L.log_verdict(cfg, slug)


def commands(groups) -> None:
    from .core import args as A
    c = groups[""].add_parser("cert", help="study toward an exam: practice exams and the exam date")
    cs = c.add_subparsers(dest="verb", required=True, parser_class=A.Parser)
    a = cs.add_parser("exam", help="a practice exam: questions drawn across domains by size")
    a.add_argument("slug")
    a.add_argument("--n", type=A.count, default=20)
    a.set_defaults(run=lambda cfg, ns: exam(cfg, ns.slug, ns.n))
    a = cs.add_parser("passed", help="record a passed exam and print its credential line for facts.md")
    a.add_argument("slug")
    a.add_argument("--on", help="the day you passed, YYYY-MM-DD (default today)")
    a.add_argument("--emit", action="store_true", help="print a block to paste into facts.md")
    a.add_argument("--clear", action="store_true", help="forget the pass: the topic goes back on the schedule")
    a.set_defaults(run=lambda cfg, ns: passed(cfg, ns.slug, ns.on, ns.emit, ns.clear))
    a = cs.add_parser("assessment", help="record or show an outside (vendor) practice assessment, per area")
    a.add_argument("slug")
    a.add_argument("--source", help="who wrote it, e.g. 'Microsoft Practice Assessment'")
    a.add_argument("--area", action="append", default=[],
                   help="DOMAIN[,DOMAIN]=PERCENT, once per area the assessment scored")
    a.add_argument("--overall", type=int, help="the overall percent, if it gave one")
    a.add_argument("--on", help="the day you took it, YYYY-MM-DD (default today)")
    a.add_argument("--note", help="how far to trust it, e.g. 'several answers guessed from context'")
    a.set_defaults(run=_assessment)
    a = cs.add_parser("exam-date", help="show, set or clear a topic's exam date")
    a.add_argument("slug")
    g = a.add_mutually_exclusive_group()
    g.add_argument("--set")
    g.add_argument("--clear", action="store_true")
    a.set_defaults(run=lambda cfg, ns: set_exam_date(cfg, ns.slug, ns.set, ns.clear))
