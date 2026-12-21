"""Session: the one read-only view a tutor starts a study session from, and the tutor's notes.

`ken session SLUG` prints, in order: the topic's settings (intent, depth, chosen start), where you
are on the scale and what the on-ramp says, the tutor's last notes on this topic and on the learner,
the questions left open, the scouted branches now reached, and what `next` says for this topic. A
tutor reads this one output to pick its mode; nothing here is stored.

`ken session` with no topic is the pause before that: where every topic stands in a few lines (the focus,
the last close, exam dates that are near or past, what is due), and no suggestion. It picks nothing.

`ken note SLUG "..."` / `ken note --learner "..."` append a dated note to topics/<slug>/tutor.md or
learner.md in the home: how this learner learns (an analogy that landed, a framing that failed, what
to lead with next time). Notes are prose, never evidence: no credit or schedule reads them.

`ken profile` is the curated page on top of those notes (profile.md: who, goals, background by
field, how to teach them, what to watch for), rewritten by the tutor when a note changes a rule and
stamped with the day it was last brought up to date. `session` prints the profile and then only the
learner notes written since that day, so the notes stay the log and the profile stays short.
"""
from __future__ import annotations

import re

from . import loop
from .core import branches as B
from .core import focus as FO
from .core import graph as SG
from .core import height as HT
from .core import home as H
from .core import learn as L
from .core import marks as MK
from .core import onramp as O
from .core.errors import NOT_EVALUABLE, NotEvaluable, OK, UsageError

# what the tutor does at each height, by the line's intent; the router copies it
MOVES = {
    ("understand", 0): ("teach", "ask their guess first (record --mode predict), then explain in chunks around a concrete "
                                 "example; the learner interrupts; close every chunk with one act by them (say it back, predict "
                                 "the next step, or one 'why does that follow?')"),
    ("understand", 1): ("recall, then teach the gap", "open with cold recall, no hints; feedback; then shorter "
                                                      "explanations, hints before answers, confidence before each reveal"),
    ("understand", 2): ("they explain first", "they explain it; you fill the gaps and push on the weak step; weave in "
                                             "one old idea they could confuse with it"),
    ("understand", 3): ("they teach it", "roles flip: they teach you, you play a novice and ask follow-ups, then "
                                         "bring a new case (a graded dialogue)"),
    ("pass", 0): ("teach to the exam", "worked example first, at exam level; close each chunk with their act"),
    ("pass", 1): ("recall with hints", "cold recall, then the hint ladder (question, hint, partial, answer last)"),
    ("pass", 2): ("exam questions", "exam-format questions, untimed, feedback after"),
    ("pass", 3): ("exam questions cold", "exam-format questions cold, at the exam's pace"),
}
IN_PLAY = 6


PROFILE = """# Learner profile

Updated:

<!-- The curated page a tutor reads first. Fill it from the learner notes, then set Updated to the
     day (YYYY-MM-DD); until then session shows every note. Rewrite it (do not append) when a note
     changes a rule, then `ken profile --folded`: it sets Updated to today and counts the notes
     taken in, so session shows only the notes written after that. -->

## Who

## Goals

## Background by field

<!-- One line per field: where they stand and what that means for teaching (math, security, ...). -->

## How to teach them

## Watch for
"""


def _profile_path(cfg):
    return cfg.home / "profile.md"


def profile_updated(cfg) -> str:
    """The profile's `Updated:` day, "" when there is no profile or no readable day."""
    p = _profile_path(cfg)
    if not p.is_file():
        return ""
    m = re.search(r"^Updated:\s*(\d{4}-\d{2}-\d{2})\s*$", H.read_text(p, "learner profile"), re.M)
    return m.group(1) if m else ""


def profile_folded(cfg):
    """How many learner notes the profile says it has taken in (its `Folded:` line), or None."""
    p = _profile_path(cfg)
    if not p.is_file():
        return None
    m = re.search(r"^Folded:\s*(\d+)\s*$", H.read_text(p, "learner profile"), re.M)
    return int(m.group(1)) if m else None


def _stamp_folded(cfg) -> int:
    """Mark every learner note written so far as taken into the profile: Updated is today and
    Folded is their count, so a note folded in on the day it was written stops showing as new."""
    p = _profile_path(cfg)
    if not p.is_file():
        raise UsageError(f"no profile yet; `{H.PROG} profile --scaffold` writes one")
    n = len(last_notes(_notes_path(cfg), None))
    text = H.read_text(p, "learner profile")
    text = re.sub(r"^Folded:.*\n", "", text, flags=re.M)
    stamp = f"Updated: {H.today().isoformat()}\nFolded: {n}\n"
    if re.search(r"^Updated:.*$", text, re.M):
        text = re.sub(r"^Updated:.*\n?", lambda _m: stamp, text, count=1, flags=re.M)
    else:
        head, _, rest = text.partition("\n")
        text = f"{head}\n\n{stamp}{rest}"
    H.write_text(p, text)
    print(f"profile: Updated {H.today().isoformat()}, {n} learner note(s) folded in; session shows only later ones")
    return OK


def profile(cfg, scaffold=False, folded=False) -> int:
    p = _profile_path(cfg)
    if folded:
        return _stamp_folded(cfg)
    if scaffold:
        if p.exists():                      # a file or anything else in the way: never overwritten
            print(f"{p.name} exists; nothing written")
            return OK
        H.write_text(p, PROFILE)
        print(f"wrote {p.name}: fill it from {_notes_path(cfg).name}, keep it short, then set its Updated day")
        return OK
    if not p.is_file():
        print(f"no profile yet; `{H.PROG} profile --scaffold` writes one to fill from the learner notes")
        return OK
    print(H.read_text(p, "learner profile"), end="")
    return OK


def _notes_path(cfg, slug=None):
    return (L.tdir(cfg, slug) / "tutor.md") if slug else (cfg.home / "learner.md")


def note(cfg, slug=None, text="", learner=False) -> int:
    if not text.strip():
        raise UsageError("a note needs text")
    H.one_line(text.strip(), "a note")       # a line break would start a dated section of its own
    if learner and slug:
        raise UsageError("--learner notes are about you across topics: give no topic with it")
    if not learner:
        if not slug:
            raise UsageError("give a topic, or --learner for a note about you across topics")
        L.need_topic(cfg, slug)
    p = _notes_path(cfg, None if learner else slug)
    head = "# Notes on the learner\n" if learner else f"# Tutor notes: {slug}\n"
    body = H.read_text(p, "notes file") if p.exists() else head
    day = H.today().isoformat()
    if f"\n## {day}\n" not in body:
        body = body.rstrip("\n") + f"\n\n## {day}\n"
    text = re.sub(rf"^{day}\s*:\s*", "", text.strip())      # the heading already carries the day
    if not text:
        raise UsageError("a note needs text")
    body = body.rstrip("\n") + f"\n- {text}\n"
    H.write_text(p, body)
    print(f"note: added to {p.relative_to(cfg.home)}")
    return OK


def last_notes(path, n=3) -> list:
    """The last n bullet notes, each prefixed with its date heading."""
    if not path.exists():
        return []
    out, day = [], ""
    for line in H.read_text(path, "notes file").splitlines():
        m = re.match(r"^## (\d{4}-\d{2}-\d{2})\s*$", line)
        if m:
            day = m.group(1)
        elif line.startswith("- "):
            out.append(f"{day}: {line[2:]}")
    return out if n is None else out[-n:]


def session_data(cfg, slug, brief=False) -> dict:
    """Everything `session` shows, as data: the text view and `--json` both read this."""
    L.need_topic(cfg, slug)
    conf = L.load_config(cfg, slug)
    cons = L.load_state(cfg, slug)["concepts"]
    complete = L.get_key(conf, "complete")
    lane = L.lane_of(cfg, slug)
    intent, depth = conf.get("intent", ""), conf.get("depth", "")
    d = {"topic": slug, "title": conf.get("title", slug), "lane": lane,
         "complete": str(complete) if complete else None,
         "keep_studying": bool(complete) and conf.get("keep_studying") is True,
         "intent": intent or None, "depth": depth or None,
         "intent_differs": sum(1 for c in cons.values()
                               if O.concept_setting(cfg, slug, c, "intent") not in ("", intent)),
         "exam_drift": _exam_drift(cfg, slug, conf, cons)}
    fo = FO.current(cfg)
    d["focus"] = None if fo["focus"] == FO.AUTO else {"focus": fo["focus"],
                                                       "outside": fo["focus"] not in (slug, lane)}
    path = O.rungs(cfg, slug)
    d["scale"] = None
    placement_damaged = []
    if path:
        rows, placement_damaged = O.read(cfg, slug)
        st = O.placed(cfg, slug, rows, len(path))
        d["scale"] = {"rungs": list(path), "start": st["start"], "chosen": bool(st.get("chosen")),
                      "climbing": O.climbing(cons, path, st["start"]), "empty_rungs": O.empty_rungs(cons, path)}
    try:
        d["trail"] = [{"topic": s["topic"], "concept": s["concept"]} for s in MK.stack(cfg)]
        d["trail_damaged"] = None
    except NotEvaluable as e:             # a way back is an aid: losing it does not stop the session
        d["trail"], d["trail_damaged"] = [], str(e)
    d["marks_damaged"] = [str(p) for p in MK.read_marks(cfg, slug)[1]]
    d["marked_problems"] = [k for k, v in MK.current(cfg, slug).items() if v == "problem"]
    step = O.next_step(cfg, slug)
    d["onramp"] = {"argv": [H.PROG, *step[0]], "why": step[1]} if step else None
    d["in_play"] = _ideas_in_play(cfg, slug, cons, step)
    taught = sorted(((c.get("last_taught"), k) for k, c in cons.items() if c.get("taught")), reverse=True)
    d["taught"] = {"count": len(taught), "last": taught[0][1], "date": taught[0][0]} if taught else None
    # tutor notes on this topic: the last few. On the learner: the profile, then the notes since it was
    # last brought up to date; with no profile, every learner note (they are standing facts)
    d["tutor_notes"] = last_notes(_notes_path(cfg, slug), 3)
    from . import gaps as GP              # the last misses of the teaching here: not to be repeated
    last, total, damaged = GP.latest(cfg, slug)
    d["tutor_gaps"] = {"damaged_rows": len(damaged), "total": total,
                       "last": [{"date": g["date"], "kind": g["kind"], "gap": g["gap"], "by": g.get("by") or "tutor"}
                                for g in last]}
    from . import proposals as PR         # how well the tutor reads this learner, before it proposes again
    d["proposals"] = PR.summary_line(cfg, slug) or None
    learner = last_notes(_notes_path(cfg), None)
    d["profile"], d["learner_notes"], d["notes_in_profile"] = None, learner, 0
    if _profile_path(cfg).is_file():
        day = profile_updated(cfg)
        future = bool(day) and day > H.today().isoformat()
        stated, day = day, ("" if future else day)
        body = [ln for ln in re.sub(r"<!--.*?-->", "",
                                    H.read_text(_profile_path(cfg), "learner profile"), flags=re.S).splitlines()
                if ln.strip() and not ln.startswith(("# ", "Updated:", "Folded:"))]
        newer = [x for x in learner if x[:10] >= day] if day else learner     # a same-day note shows
        n = profile_folded(cfg)
        # a Folded count is exact where the day is not: notes are appended, so the first n are in.
        # More counted than exist means notes were removed: the count is not trusted, the day rule holds
        if day and n is not None and n <= len(learner):
            newer = learner[n:]
        d["profile"] = {"updated": stated or None, "future_day": future, "line_count": len(body),
                        "lines": None if brief else body}
        d["learner_notes"], d["notes_in_profile"] = newer, len(learner) - len(newer)
    rows, _d = L.history(cfg, slug)
    d["open_questions"] = [q for r in rows if r.get("mode") == "dialogue" for q in r.get("open", [])]
    d["branches_reached"] = [{"source": x["source"], "gap": x["gap"]}       # scouted branches and other offers
                             for x in B.provider_offers(cfg, slug)]
    d["offers_damaged"] = B.offers_damaged(cfg)
    pick = next(e for e in loop.evaluate(cfg, topic=slug) if e["status"] == "fired")
    d["next"] = {"argv": pick["argv"], "reason": pick["reason"]}
    d["placement_damaged_rows"] = len(placement_damaged)
    d["log"] = L.log_check(cfg, slug)
    # every aid above was shown without what could not be read; the session still runs, and says so
    aids_damaged = (d["trail_damaged"] or d["marks_damaged"] or d["tutor_gaps"]["damaged_rows"]
                    or d["placement_damaged_rows"] or d["offers_damaged"])
    d["code"] = max(d["log"]["code"], NOT_EVALUABLE if aids_damaged else OK)
    return d


def session_lines(d) -> list:
    slug, out = d["topic"], []
    out.append(f"session: {d['title']} ({slug}), {d['lane']} lane"
               + (f", complete (passed {d['complete']})" if d["complete"] else "")
               + (", still studied" if d["keep_studying"] else ""))
    over = d["intent_differs"]
    out.append(f"  intent: {d['intent'] or 'not set'}" + (f" ({over} concept(s) differ, by line or rung)" if over else "")
               + f"; depth: {d['depth'] or 'not set'}")
    drift = d["exam_drift"]
    if drift:
        out.append(f"  exam readiness NOT MEASURED: {len(drift)} exam-scope concept(s) set to understand/mechanism "
                   f"(e.g. {drift[0]}); recalls there grade depth the exam does not ask. Split: mark the depth "
                   f"on-ramps `:: scope:depth` (or `{H.PROG} move` them to their own topic) and set the exam lines "
                   f"intent pass, depth exam (`{H.PROG} settings {slug} --intent pass --depth exam`)")
    fo = d["focus"]
    if fo:
        out.append(f"  focus: {fo['focus']}" + (f" (this session is outside it; `{H.PROG} focus {slug}` to pivot here)"
                                                if fo["outside"] else ""))
    sc = d["scale"]
    if sc:
        path, start, on = sc["rungs"], sc["start"], sc["climbing"]
        how = "by choice" if sc["chosen"] else "from placement" if start is not None else "not placed"
        out.append(f"  scale: {len(path)} rungs; start {start if start is not None else '-'} ({how})"
                   + (f"; climbing rung {on} ({path[on]})" if on is not None else ""))
        if sc["empty_rungs"]:
            out.append(f"  {O.empty_line(sc['empty_rungs'], path, slug)}")
    if d["placement_damaged_rows"]:
        out.append(f"  DAMAGED placement: {d['placement_damaged_rows']} row(s) not read; the start above was placed "
                   f"without them (`{H.PROG} doctor`)")
    if d["trail_damaged"]:
        out.append(f"  DAMAGED {d['trail_damaged']}")
    elif d["trail"]:
        out.append("  trail: " + " > ".join(f"{s['topic']}/{s['concept']}" for s in d["trail"])
                   + f"; return with `{H.PROG} trail --back`")
    out += [f"  DAMAGED {p}; marks are ignored until it is fixed" for p in d["marks_damaged"]]
    if d["marked_problems"]:
        out.append(f"  you marked as a problem: {', '.join(d['marked_problems'])}")
    if d["onramp"]:
        out.append(f"  on-ramp: {' '.join(d['onramp']['argv'])}  ({d['onramp']['why']})")
    out += _in_play_lines(d["in_play"], slug)
    if d["taught"]:
        out.append(f"  taught so far: {d['taught']['count']} concept(s); last {d['taught']['last']} on {d['taught']['date']}")
    out.append("  tutor notes: " + ("none yet" if not d["tutor_notes"] else ""))
    out += [f"    {x}" for x in d["tutor_notes"]]
    from . import gaps as GP
    tg = d["tutor_gaps"]
    if tg["damaged_rows"]:
        out.append(f"  tutor gaps: NOT EVALUABLE, {tg['damaged_rows']} damaged line(s) in {GP.LEDGER}; see `{H.PROG} doctor`")
    elif tg["last"]:
        out.append(f"  tutor gaps here: {tg['total']}; the last {len(tg['last'])} (do not repeat them):")
        out += [f"    {g['date']} {GP.line(g)}" for g in tg["last"]]
    if d["proposals"]:
        out.append(f"  {d['proposals']}")
    pf, newer = d["profile"], d["learner_notes"]
    if pf:
        day = "" if pf["future_day"] else (pf["updated"] or "")
        if pf["future_day"]:
            out.append(f"  learner profile: Updated {pf['updated']} is later than today; read as no day, so every note shows")
        if pf["lines"] is None:
            out.append(f"  learner profile (updated {day or 'on no stated day'}): {pf['line_count']} line(s), "
                       f"not shown (--brief); `{H.PROG} profile` prints it")
        else:
            out.append(f"  learner profile (updated {day or 'on no stated day'}):")
            out += [f"    {ln}" for ln in pf["lines"]]
        older = d["notes_in_profile"]
        out.append("  learner notes since the profile: " + ("none" if not newer else f"{len(newer)} (fold them in)")
                   + (f"; {older} older one(s) are in the profile" if older else ""))
    else:
        out.append("  learner notes: " + ("none yet" if not newer else f"(no profile yet: `{H.PROG} profile --scaffold`)"))
    out += [f"    {x}" for x in newer]
    opened = d["open_questions"]
    if opened:
        out.append(f"  open questions: {len(opened)}; latest: {opened[-1][:100]}")
    if d["offers_damaged"]:
        out.append(f"  branches reached: NOT EVALUABLE in full, {len(d['offers_damaged'])} unreadable line(s) "
                   f"(first: {d['offers_damaged'][0]})")
    reached = d["branches_reached"]
    if reached:
        out.append(f"  predicted branches reached ({len(reached)}): offer when the gap shows")
        out += [f"    {x['source']} {x['gap'][:90]}" for x in reached[:5]]
    out.append(f"  next here: {' '.join(d['next']['argv'])}  ({d['next']['reason']})")   # argv starts with the program
    out.append(f"  record: taught -> `{H.PROG} taught {slug} CONCEPT`; a graded dialogue -> "
               f"`{H.PROG} talk {slug} CONCEPT --protocol`; a note on how this learner learns -> `{H.PROG} note {slug} \"...\"`")
    return out


EXAM_NEAR = 21      # days before an exam date at which the overview asks whether it still holds


def overview_data(cfg) -> dict:
    """Where every scheduled topic stands, for a session opened with no topic. Facts only: what to do
    next is the learner's answer, so nothing here suggests it."""
    from . import journal_rows as J
    today = H.today()
    cur = FO.current(cfg)
    closes, damaged = J.read(cfg)
    damaged = [f"{J.LEDGER}: {p}" for p in damaged]
    due, exams, code = [], [], NOT_EVALUABLE if damaged else OK
    known = L.topics(cfg)
    for t in known:
        try:
            if L.off_schedule(cfg, t):
                continue
            ex = L.exam_date(L.load_config(cfg, t))
            chk = L.log_check(cfg, t)
            code = max(code, chk["code"])
            if chk["code"] != OK:
                damaged.append(f"{t}: its record cannot be read in full, or the stored view disagrees with it "
                               f"(`{H.PROG} validate {t}`)")
            due.append({"topic": t, "due": len(L.due_list(cfg, t))})
        except NotEvaluable as e:
            damaged.append(f"{t}: {e}")
            code = max(code, NOT_EVALUABLE)
            continue
        if ex and (ex - today).days <= EXAM_NEAR:
            exams.append({"topic": t, "date": ex.isoformat(), "days": (ex - today).days})
    last = sorted(closes, key=lambda r: r["date"])[-1] if closes else None      # stable: the latest of that day
    return {"topics": len(known), "scheduled": len(due),
            "focus": None if cur["focus"] == FO.AUTO or cur["gone"] else cur["focus"],
            "last_close": {"topic": last["topic"], "date": last["date"], "fuzzy": last.get("fuzzy") or None} if last else None,
            "exams": sorted(exams, key=lambda x: x["date"]),
            "due": sorted((x for x in due if x["due"]), key=lambda x: (-x["due"], x["topic"])),
            "damaged": damaged, "code": code if known else NOT_EVALUABLE}


def overview_lines(d) -> list:
    from .certs import past_exam
    if not d["topics"]:
        return [f"NOT EVALUABLE no topics yet; `{H.PROG} plan SLUG` starts one"]
    out = [f"where things stand: {d['scheduled']} topic(s) on the schedule"
           + (f", focus {d['focus']}" if d["focus"] else ", no focus set")]
    if c := d["last_close"]:
        out.append(f"  last closed: {c['topic']} on {c['date']}" + (f"; still fuzzy: {c['fuzzy']}" if c["fuzzy"] else ""))
    for x in d["exams"]:
        out.append(f"  exam: {x['topic']}: " + (past_exam(x["topic"], x["date"]) if x["days"] < 0 else
                                              f"{x['date']}, in {x['days']} day(s): does that date still hold?"))
    shown = d["due"][:5]
    out.append("  due: " + (", ".join(f"{x['topic']} {x['due']}" for x in shown) if shown else "nothing")
               + (f", and {len(d['due']) - 5} more topic(s)" if len(d["due"]) > 5 else ""))
    out += [f"  NOT EVALUABLE {p}" for p in d["damaged"]]
    out.append(f"nothing is chosen: ask what they want to do, then `{H.PROG} session TOPIC`")
    return out


def session(cfg, slug=None, brief=False, as_json=False) -> int:
    if slug is None:
        d = overview_data(cfg)
        if as_json:
            H.print_json(d)
        else:
            print("\n".join(overview_lines(d)))
        return d["code"]
    d = session_data(cfg, slug, brief)
    if as_json:
        H.print_json(d)
    else:
        print("\n".join(session_lines(d)))
    L.warn_log(slug, d["log"])
    return d["code"]


def is_cert(conf: dict) -> bool:
    """A topic studied toward an exam: the cert outlet, or a Certification origin."""
    return L.has_outlet(conf, "cert") or str(conf.get("origin", "")).strip().lower() == "certification"


def _exam_drift(cfg, slug, conf, cons) -> list:
    """A cert topic whose exam lines are set to understand (or taught at mechanism depth
    or deeper) grades depth the exam never asks, so its record cannot say where the learner stands at
    the exam's level: those concepts, for the view to say so and how to split. A curiosity topic is
    never warned."""
    if not is_cert(conf):
        return []
    return [k for k, c in cons.items() if c.get("scope", "exam") != "depth"
            and (O.concept_setting(cfg, slug, c, "intent") == "understand"
                 or O.concept_setting(cfg, slug, c, "depth") in ("mechanism", "first-principles"))]


def _ideas_in_play(cfg, slug, cons, step):
    """Per idea in play (the on-ramp's, then due, then last taught): its height and the foundations
    under it; then the one mode the router copies. None when nothing is in play."""
    today = H.today().isoformat()
    picks = [a for a in (step[0] if step else []) if a in cons][:1]
    picks += sorted((k for k, c in cons.items() if c.get("due") and c["due"] <= today), key=lambda k: cons[k]["due"])
    picks += [k for _d, k in sorted(((c.get("last_taught"), k) for k, c in cons.items() if c.get("taught")), reverse=True)]
    seen, play = set(), []
    for k in picks:
        if k not in seen:
            seen.add(k)
            play.append(k)
    if not play:
        return None
    g = SG.build(cfg, slug)
    rows, first = [], None
    for k in play[:IN_PLAY]:
        n, label, why, d = HT.height(cfg, slug, k)
        under = [(u, HT.height(cfg, slug, u)) for u in (g.nodes[k].first + g.nodes[k].pieces if k in g.nodes else [])]
        under += [(ref, HT.height(cfg, *ref.split("/", 1))) for ref, _up in (g.nodes[k].elsewhere if k in g.nodes else [])]
        row = {"concept": k, "height": n, "label": label, "why": why, "depth": d,
               "rests_on": [{"concept": u, "height": h[0], "label": h[1]} for u, h in under]}
        rows.append(row)
        if first is None and not L.taught_today(cons[k]):
            first = row
    mode = None
    if first is not None:
        k, n = first["concept"], first["height"]
        intent = O.concept_setting(cfg, slug, cons[k], "intent") or "understand"
        name, how = MOVES[(intent, n)]
        mode = {"name": name, "concept": k, "height": n, "label": first["label"], "depth": first["depth"],
                "intent": intent, "how": how,
                "pull_up_first": [u["concept"] for u in first["rests_on"] if u["height"] >= 1] if n <= 1 else []}
    return {"ideas": rows,
            "wide_first": sorted({p for p in (L.wide_first(cfg, slug, k) for k in play[:IN_PLAY]) if p}),
            "taught_today": [{"concept": k, "first_recall": cons[k]["due"]} for k in play if L.taught_today(cons[k])],
            "mode": mode}


def _in_play_lines(ip, slug) -> list:
    if ip is None:
        return []
    out = [f"  ideas in play (height: {', '.join(f'{i} {n}' for i, n in enumerate(HT.LEVELS))}):"]
    for r in ip["ideas"]:
        under = ", ".join(f"{u['concept']} ({u['height']} {u['label']})" for u in r["rests_on"])
        out.append(f"    {r['concept']}: {r['height']} {r['label']} at {r['depth']} ({r['why']})"
                   + (f"; rests on {under}" if under else ""))
    if ip["wide_first"]:              # wide, then deep: a piece in play whose whole has no overview yet
        out.append(f"  wide first: no overview recorded for {', '.join(ip['wide_first'])}; give the whole shape "
                   f"before its pieces (`{H.PROG} taught {slug} CONCEPT --overview`)")
    if ip["taught_today"]:            # a teaching day reads as one: no cold recall of what was just taught
        said = ", ".join(f"{t['concept']}; first cold recall {t['first_recall']}" for t in ip["taught_today"])
        out.append(f"  taught today: {said} (a quiz on it today is a repeat, no credit)")
    m = ip["mode"]
    if m is None:
        out.append("  mode: nothing else in play here today; stop, or teach the next idea on the scale")
        return out
    pull = m["pull_up_first"]
    out.append(f"  mode: {m['name']}, {m['concept']} at height {m['height']} ({m['label']}), depth {m['depth']}, "
               f"intent {m['intent']}" + (f"; foundations to pull up from them first: {', '.join(pull)}" if pull else "")
               + f"\n    how: {m['how']}")
    return out


def _taught(cfg, ns) -> int:
    L.taught(cfg, ns.slug, ns.concept, ns.note, depth=ns.depth, overview=ns.overview)
    return L.log_verdict(cfg, ns.slug)


def commands(groups) -> None:
    g = groups[""]
    a = g.add_parser("session", help="start a study session: settings, where you are, tutor notes, open questions, "
                                     "reached scouts and what to do next in this topic; with no topic, where they all stand")
    a.add_argument("slug", nargs="?")
    a.add_argument("--brief", action="store_true", help="leave the learner profile's text out (a second look "
                                                        "in the same sitting); new notes still show")
    a.add_argument("--json", action="store_true", help="print the same view as JSON, for scripts and assistants")
    a.set_defaults(run=lambda cfg, ns: session(cfg, ns.slug, ns.brief, ns.json))
    a = g.add_parser("note", help="a dated tutor note on how you learn: per topic, or --learner across topics")
    a.add_argument("slug", nargs="?")
    a.add_argument("text")
    a.add_argument("--learner", action="store_true")
    a.set_defaults(run=lambda cfg, ns: note(cfg, ns.slug, ns.text, ns.learner))
    a = g.add_parser("profile", help="the curated learner profile the tutor reads first (profile.md); "
                                     "--scaffold writes the template")
    a.add_argument("--scaffold", action="store_true")
    a.add_argument("--folded", action="store_true", help="the profile now holds every learner note written "
                                                         "so far: set Updated to today and count them")
    a.set_defaults(run=lambda cfg, ns: profile(cfg, ns.scaffold, ns.folded))
    a = g.add_parser("taught", help="record that a concept was taught today (teach mode): no credit; its first cold "
                                        "recall is scheduled for tomorrow")
    a.add_argument("slug")
    a.add_argument("concept")
    a.add_argument("--note", default="", help="what was covered")
    a.add_argument("--depth", default="", choices=("",) + L.DEPTHS, help="how deep it was taught")
    a.add_argument("--overview", action="store_true",
                   help="the wide pass: the whole idea and its pieces named, before going deep into one")
    a.set_defaults(run=_taught)
