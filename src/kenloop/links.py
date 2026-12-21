"""Links: how a concept in one topic relates to a concept in another (lens model, stage 1).

The same idea turns up in a cert, in a topic of your own and in a job. Asked to label 57 such pairs
(2026-12-04), the learner called none of them "the same": a cert line is a SLICE of a concept that a
topic of your own covers in full ("certs cover a small subsection of the totality of the full breadth
of a full path or ladder up"). So a link here is not identity. It is one of:

    contains   the higher-level end holds the lower one as its slice (a deep-learning topic's attention
               over AI-901 1.2.a); the direction comes from the two ends' `level`, never from the order typed
    related    two peers at one level (KQL hunting and Splunk searching)
    before     a sequence: you need the first to get to the second (MITRE's hypothesis, then DFIR's evidence)

    ken link A B --why "..." [--rel contains|related|before] [--by tutor]
    ken link A B --retract --why "..."
    ken links [TOPIC] [--pending] | --confirm A B | --from-same [--apply]

A and B are `topic/concept` (a concept may be given as anything `resolve_concept` accepts). A row by
the tutor is a PROPOSAL: it counts for nothing until the learner confirms it (a learner row for the same
pair). Every end is stored as written and resolved at READ time through renames and moves, so a renamed
or moved concept keeps its links; an end that no longer resolves is reported, never dropped.

Stage 2 (coverage) reads only CONFIRMED `contains` links, one way: the holder's evidence covers the
slice below it (registered into height's COVERS, so crypto's recall raises the Sec+ line it holds), and
going up a slice is a partial cover only, shown by `ken lens`, never pooled. Covered is SHOWN, never
skipped: no schedule reads a link, so a covered line is still asked in its own topic.

    ken lens SLUG       # per line: held here, covered from a holder, or a lower slice's part held

The log is the record: links.jsonl is append-only and STRICT (a skipped row would change what the rest
means).
"""
from __future__ import annotations

from .core import height as HT
from .core import home as H
from .core import learn as L
from .core import ledger as LG
from .core.errors import NOT_EVALUABLE, OK, NotEvaluable, UsageError

LEDGER = "links.jsonl"
RELS = ("contains", "related", "before")
BY = ("learner", "tutor")
RANK = {t: i for i, t in enumerate(L.TIERS)}


def _path(cfg):
    return cfg.home / LEDGER


def _end(v) -> bool:
    return isinstance(v, str) and v.count("/") == 1 and all(v.split("/"))


def _check(r) -> None:
    H.iso_date(r["date"])
    if r.get("op") not in ("link", "retract"):
        raise ValueError("a link row is link or retract")
    if not (_end(r.get("a")) and _end(r.get("b"))) or r["a"] == r["b"]:
        raise ValueError("a link joins two different topic/concept ends")
    if not isinstance(r.get("why"), str) or not r["why"].strip():
        raise ValueError("a link row says why")
    if r.get("by") not in BY:
        raise ValueError(f"by {r.get('by')!r}")
    if r["op"] == "link" and r.get("rel") not in RELS:
        raise ValueError(f"rel {r.get('rel')!r}")


def read(cfg) -> list:
    """Every row, in file order. Strict: a damaged line raises NotEvaluable."""
    return LG.read(_path(cfg), _check)[0]


def _pair(a, b, rel) -> tuple:
    """The key a link is decided on: ordered for contains/before, unordered for related."""
    return (a, b) if rel in ("contains", "before") else tuple(sorted((a, b)))


def state(cfg) -> dict:
    """{(a, b, rel): link} for every link standing now (proposed or confirmed). Each relation on a pair
    is its own link: keyed without rel, a 'before' proposed after a 'related' was swallowed and a
    learner row meant for one confirmed the other. A retract ends every link on its
    two ends, whatever the relation (the learner says the two are not linked); a later link starts
    again. A learner row on a proposed link confirms it."""
    out: dict = {}
    for r in read(cfg):
        if r["op"] == "retract":
            for k in [k for k in out if set(k[:2]) == {r["a"], r["b"]}]:
                del out[k]
            continue
        k = (*_pair(r["a"], r["b"], r["rel"]), r["rel"])
        cur = out.get(k)
        if cur is None:
            out[k] = {"a": k[0], "b": k[1], "rel": r["rel"], "date": r["date"], "why": r["why"],
                      "proposed_by": r["by"], "confirmed": r["by"] == "learner"}
        elif r["by"] == "learner":
            cur.update(confirmed=True, confirmed_on=r["date"])
    return out


_LISTED: dict = {}


def _listed(cfg, t: str):
    """The concept ids topic t's syllabus.md lists now, or None when it cannot say (no file, or one
    that does not parse: integrity reports that). Read once per file version."""
    p = L.tdir(cfg, t) / "syllabus.md"
    try:
        st = p.stat()
    except OSError:
        return None
    key = (str(p), st.st_mtime_ns, st.st_size)
    if key not in _LISTED:
        try:
            _LISTED[key] = {c["cid"] for c in L.parse_syllabus(H.read_text(p, "syllabus"))}
        except (UsageError, NotEvaluable):
            _LISTED[key] = None
    return _LISTED[key]


def resolve(cfg, end: str) -> tuple:
    """(topic, concept id) an end names NOW (renames, then moves), or raise UsageError when the
    concept is gone from that topic: not a concept there, or its line was taken out of syllabus.md
    (its history stays in the log, but it no longer stands for anything: it lends no cover)."""
    t, cid = end.split("/", 1)
    t, cid = L.locate(cfg, t, cid)
    L.need_topic(cfg, t)
    if cid not in L.load_state(cfg, t)["concepts"]:
        raise UsageError(f"{end} resolves to {t}/{cid}, which is not a concept there")
    listed = _listed(cfg, t)
    if listed is not None and cid not in listed:
        raise UsageError(f"{end} resolves to {t}/{cid}, which is no longer in {t}'s syllabus.md "
                         f"(`{H.PROG} rename {t} {cid} NEW-ID` carries its history to a new line)")
    return t, cid


def level_of(cfg, topic, cid) -> str:
    """The end's level: its own line, else its rung, else its topic ("" when none is set)."""
    c = L.load_state(cfg, topic)["concepts"][cid]
    return L.concept_setting(cfg, topic, c, "level")


def links(cfg, confirmed_only=False) -> tuple:
    """([link with resolved ends], [problem]). A link whose end no longer resolves is a problem,
    never silently dropped. Proposals are kept unless confirmed_only."""
    out, problems = [], []
    for v in state(cfg).values():
        if confirmed_only and not v["confirmed"]:
            continue
        try:
            ra, rb = resolve(cfg, v["a"]), resolve(cfg, v["b"])
        except (UsageError, NotEvaluable) as e:
            problems.append(f"{v['a']} {v['rel']} {v['b']}: {e}")
            continue
        out.append({**v, "ra": ra, "rb": rb})
    return out, problems


def _now(cfg, end: str) -> str:
    """An end as it resolves now, or as written when it no longer resolves."""
    try:
        return "/".join(resolve(cfg, end))
    except (UsageError, NotEvaluable):
        return end


def _joins(cfg, k: tuple, a: str, b: str) -> bool:
    """Does the link keyed `k` join a and b in either order (both given as they resolve now)?"""
    return {_now(cfg, e) for e in k[:2]} == {a, b}


def _on(cfg, k: tuple, a: str, b: str) -> bool:
    """Is the link keyed `k` the link a -> b? Direction counts for contains and before (A before B is
    not B before A); related has none."""
    ends = tuple(_now(cfg, e) for e in k[:2])
    return ends == (a, b) if k[2] in ("contains", "before") else set(ends) == {a, b}


def _parse_end(cfg, ref: str) -> str:
    if ref.count("/") < 1:
        raise UsageError(f"{ref!r}: give an end as topic/concept")
    t, c = ref.split("/", 1)
    L.need_topic(cfg, t)
    return f"{t}/{L.resolve_concept(L.load_state(cfg, t), c)}"


def _orient(cfg, a: str, b: str, rel: str) -> tuple:
    """(a, b) for the row. contains: the higher level first, decided by the levels, never by the order
    typed. Unset levels or one level refuse contains: the direction is not guessed."""
    if rel != "contains":
        return a, b
    la, lb = (level_of(cfg, *e.split("/", 1)) for e in (a, b))
    if not la or not lb:
        missing = [e.split("/")[0] for e, lv in ((a, la), (b, lb)) if not lv]
        raise UsageError(f"contains needs both levels to say which end is the whole: no level on "
                         f"{', '.join(missing)} (`{H.PROG} settings TOPIC --level ...`, or `:: level:` on the line); if neither "
                         "holds the other, they are peers: `--rel related`")
    if la == lb:
        raise UsageError(f"both ends are {la}: peers are related (--rel related), or a sequence (--rel before)")
    return (a, b) if RANK[la] > RANK[lb] else (b, a)


def link(cfg, a, b, why, rel="contains", by="learner") -> int:
    if not why.strip():
        raise UsageError('--why "..." is required: what the link rests on, e.g. --why "both are ratios"')
    a, b = _parse_end(cfg, a), _parse_end(cfg, b)
    if a == b:
        raise UsageError("a link joins two different concepts")
    a, b = _orient(cfg, a, b, rel)
    standing = state(cfg)
    if rel == "before":
        back = next((v for k, v in standing.items() if k[2] == "before" and _on(cfg, k, b, a)), None)
        if back:
            raise UsageError(f"{a} before {b} contradicts {b} before {a} ({back['date']}); retract that one "
                             f"first (`{H.PROG} link {b} {a} --retract --why ...`)")
    cur = next((v for k, v in standing.items() if k[2] == rel and _on(cfg, k, a, b)), None)
    if cur and (cur["confirmed"] or by == "tutor"):
        print(f"already {'confirmed' if cur['confirmed'] else 'proposed'}: {a} {rel} {b} ({cur['date']})")
        return OK
    if cur:                            # confirm under the ends as first written, so the rows join
        a, b = cur["a"], cur["b"]
    LG.append(_path(cfg), {"date": H.today().isoformat(), "op": "link", "a": a, "b": b, "rel": rel,
                           "why": why, "by": by}, _check)
    word = "proposed" if by == "tutor" else "confirmed" if cur else "linked"
    print(f"{word}: {a} {rel} {b}" + ("; the learner confirms with "
                                       f"`{H.PROG} links --confirm {a} {b}`" if by == "tutor" else ""))
    return OK


def retract(cfg, a, b, why, by="learner") -> int:
    if not why.strip():
        raise UsageError("--why says why the link no longer holds")
    a, b = _parse_end(cfg, a), _parse_end(cfg, b)
    hits = [k for k in state(cfg) if _joins(cfg, k, a, b)]
    if not hits:
        raise UsageError(f"no link between {a} and {b}")
    for k in hits:                     # retract the ends as written, so the row matches what it ends
        LG.append(_path(cfg), {"date": H.today().isoformat(), "op": "retract", "a": k[0], "b": k[1], "why": why,
                               "by": by}, _check)
    print(f"retracted: {a} - {b}")
    return OK


def confirm(cfg, a, b) -> int:
    a, b = _parse_end(cfg, a), _parse_end(cfg, b)
    hits = [v for k, v in state(cfg).items() if _joins(cfg, k, a, b) and not v["confirmed"]]
    if not hits:
        raise UsageError(f"no proposed link between {a} and {b} (`{H.PROG} links --pending` lists them)")
    v = hits[0]
    LG.append(_path(cfg), {"date": H.today().isoformat(), "op": "link", "a": v["a"], "b": v["b"],
                           "rel": v["rel"], "why": v["why"], "by": "learner"}, _check)
    print(f"confirmed: {v['a']} {v['rel']} {v['b']}")
    return OK


def from_same(cfg, apply=False) -> int:
    """Propose a link for every cross-topic pair that shares a `:: same:` key. The key was written as
    identity; the learner read none of them as identity (stage 0), so each becomes a PROPOSAL with its
    relation taken from the levels: two different levels give contains, the higher end holding the
    lower (a landscape topic over a cert, and a higher cert over the one it builds on: Sec+ -> CySA+);
    one level, or a level missing, gives related. The learner confirms each: where the higher one does
    not cover the lower's part, the honest answer is to retract it, not to keep it.
    Pairs inside one topic are listed, not proposed (that is `part-of:`)."""
    groups: dict = {}
    for t in L.topics(cfg):
        for cid, c in L.load_state(cfg, t)["concepts"].items():
            if c.get("same"):
                groups.setdefault(c["same"], []).append(f"{t}/{cid}")
    standing = state(cfg)
    n = 0
    for key, ends in sorted(groups.items()):
        for i, a in enumerate(ends):
            for b in ends[i + 1:]:
                if a.split("/")[0] == b.split("/")[0]:
                    print(f"  same topic, not proposed ({key}): {a} / {b} (a `part-of:` marker if one holds the other)")
                    continue
                try:
                    # a higher cert builds on the lower one where they meet, wider or deeper (owner
                    # 2026-12-04: "sec+ -> cysa -> secx ... foundational or branches of the one before");
                    # what only one of them asks has no same: key, so no link
                    x, y = _orient(cfg, a, b, "contains")
                    rel = "contains"
                except UsageError:
                    x, y, rel = a, b, "related"
                if any(set(k[:2]) == {x, y} for k in standing):
                    continue
                n += 1
                print(f"  {'propose' if apply else 'would propose'}: {x} {rel} {y} (same:{key})")
                if apply:
                    LG.append(_path(cfg), {"date": H.today().isoformat(), "op": "link", "a": x, "b": y,
                                           "rel": rel, "why": f"from same:{key}", "by": "tutor"}, _check)
    print(f"{n} link(s) {'proposed' if apply else 'to propose (run with --apply)'} from same: keys"
          + ("; confirm each with `links --confirm A B`" if apply and n else ""))
    return OK


def show_data(cfg, topic=None, pending=False) -> dict:
    """Every standing link (resolved ends, as written when moved), optionally one topic's or only
    the proposals: as data."""
    if topic:
        L.need_topic(cfg, topic)
    rows, problems = links(cfg)
    rows = [v for v in rows if (not topic or topic in (v["ra"][0], v["rb"][0])) and (not pending or not v["confirmed"])]
    out = []
    for v in sorted(rows, key=lambda v: (v["rel"], v["ra"], v["rb"])):     # by the ends as they read now
        ra, rb = (f"{t}/{c}" for t, c in (v["ra"], v["rb"]))
        out.append({"a": ra, "rel": v["rel"], "b": rb,
                    "written": None if (ra, rb) == (v["a"], v["b"]) else {"a": v["a"], "b": v["b"]},
                    "confirmed": v["confirmed"], "proposed_by": v["proposed_by"], "date": v["date"],
                    "confirmed_on": v.get("confirmed_on"), "why": v["why"]})
    conf = sum(v["confirmed"] for v in out)
    return {"topic": topic, "pending": pending, "links": out, "confirmed": conf, "proposed": len(out) - conf,
            "problems": problems, "code": NOT_EVALUABLE if problems else OK}


def show_lines(d) -> list:
    out = []
    if not d["links"]:
        out.append("links: none" + (" pending" if d["pending"] else "") + (f" on {d['topic']}" if d["topic"] else "")
                   + f"; `{H.PROG} link A B --why ...` records one")
    for v in d["links"]:
        moved = f" (written {v['written']['a']} / {v['written']['b']})" if v["written"] else ""
        out.append(f"  {v['a']} {v['rel']} {v['b']}{moved} "
                   f"[{'confirmed' if v['confirmed'] else 'proposed by ' + v['proposed_by']}] {v['why'][:80]}")
    if d["links"]:
        out.append(f"{d['confirmed']} confirmed, {d['proposed']} proposed (a proposal counts for nothing until confirmed)")
    out += [f"NOT EVALUABLE: {p}" for p in d["problems"]]
    return out


def show(cfg, topic=None, pending=False, as_json=False) -> int:
    d = show_data(cfg, topic, pending)
    if as_json:
        H.print_json(d)
    else:
        print("\n".join(show_lines(d)))
    return d["code"]


def doctor(cfg) -> list:
    """Damaged lines, ends that no longer resolve, and contains links the levels now contradict."""
    try:
        rows, problems = links(cfg)
    except NotEvaluable as e:
        return [("NOT EVALUABLE", str(e))]
    out = [("FINDING", f"{LEDGER}: {p}") for p in problems]
    for v in rows:
        if v["rel"] != "contains":
            continue
        la, lb = level_of(cfg, *v["ra"]), level_of(cfg, *v["rb"])
        if not (la and lb and RANK[la] > RANK[lb]):
            out.append(("FINDING", f"{LEDGER}: {v['a']} contains {v['b']}, but the levels now read "
                                   f"{la or 'unset'} over {lb or 'unset'}; retract it or fix a level"))
    return out


_EDGES: dict = {}


def _stamp(cfg) -> tuple:
    """What the resolved edges depend on: the links ledger and, per topic, what moves or relevels a
    concept (renames, moves, syllabus, settings). A change to any of them reads the edges again."""
    out = []
    for f in [_path(cfg)] + [L.tdir(cfg, t) / n for t in L.topics(cfg)
                             for n in ("renames.jsonl", "moves.jsonl", "syllabus.md", "topic.json")]:
        try:
            st = f.stat()
            out.append((str(f), st.st_mtime_ns, st.st_size))
        except FileNotFoundError:
            pass
    return tuple(out)


def contains_edges(cfg) -> tuple:
    """([(holder, slice)] as resolved (topic, concept id) pairs, [problem]) for every CONFIRMED contains
    link whose levels still read holder over slice. A link the levels now contradict, or whose end no
    longer resolves, is a problem and covers nothing. Memoised on what the edges depend on."""
    key = (str(cfg.home), _stamp(cfg))
    if key in _EDGES:
        return _EDGES[key]
    try:
        rows, problems = links(cfg, confirmed_only=True)
    except NotEvaluable as e:
        return [], [str(e)]
    edges = []
    for v in rows:
        if v["rel"] != "contains":
            continue
        la, lb = level_of(cfg, *v["ra"]), level_of(cfg, *v["rb"])
        if la and lb and RANK[la] > RANK[lb]:
            edges.append((v["ra"], v["rb"]))
        else:
            problems.append(f"{v['a']} contains {v['b']}: the levels now read {la or 'unset'} over {lb or 'unset'}")
    _EDGES.clear()
    _EDGES[key] = (edges, problems)
    return edges, problems


def covers(cfg, slug, cid) -> tuple:
    """([(topic, concept id)] that hold this concept, directly or through a chain down the ladder:
    landscape over CySA+ over Sec+), [problem]). The cover seam height reads."""
    edges, problems = contains_edges(cfg)
    out, todo = [], [(slug, cid)]
    while todo:
        cur = todo.pop()
        for holder, sl in edges:
            if sl == cur and holder not in out and holder != (slug, cid):
                out.append(holder)
                todo.append(holder)
    return out, problems


def slices(cfg, slug, cid) -> list:
    """[(topic, concept id)] this concept holds directly (the lower slices it builds on)."""
    return [sl for holder, sl in contains_edges(cfg)[0] if holder == (slug, cid)]


HT.register_cover(covers)


def lens_data(cfg, slug) -> dict:
    """Per line of the topic, at its depth: held here; else covered from a holder (still asked here);
    else a lower slice's part held (a partial cover: the rest UNMEASURED); else not held yet. Every
    piece of evidence carries its age and predicted recall now, so a cert passed months ago reads as
    the foundation it is (fading or faded), never as known (height.recall_now)."""
    L.need_topic(cfg, slug)
    st = L.load_state(cfg, slug)
    problems = list(contains_edges(cfg)[1])
    damage = {}                       # topic -> why its record is not lent (read once per topic)

    def damaged(t):
        if t not in damage:
            damage[t] = HT.topic_damage(cfg, t)
            problems.extend(damage[t])
        return bool(damage[t])

    own_damaged = damaged(slug)
    peers: dict = {}                  # confirmed related / before links: shown, never lent as evidence
    try:
        for v in links(cfg, confirmed_only=True)[0]:
            if v["rel"] != "contains":
                for x, y, word in ((v["ra"], v["rb"], v["rel"]),
                                   (v["rb"], v["ra"], "after" if v["rel"] == "before" else v["rel"])):
                    if x[0] == slug:
                        peers.setdefault(x[1], []).append({"rel": word, "topic": y[0], "concept": y[1]})
    except NotEvaluable:
        pass                          # contains_edges already reported the damaged ledger
    counts = {"held here": 0, "covered": 0, "partial": 0, "not held": 0}
    borrowed = {k: 0 for k in HT.STANDING_ORDER}
    worst = HT.STANDING_ORDER.index
    edges_here = {e for pair in contains_edges(cfg)[0] for e in pair if e[0] == slug} | {(slug, k) for k in peers}
    rows = []
    for cid, c in st["concepts"].items():
        d = L.question_depth(cfg, slug, c, "practice")
        here, _ = HT.height_of(HT.own_rows(cfg, slug, cid), d)
        own_band, own_text = HT.standing(cfg, slug, cid)
        if own_damaged:
            own_band, own_text = "UNMEASURED", "this topic's record is damaged or drifted (see below)"
        best = None                       # the holder whose evidence is most likely still there
        for t, k in covers(cfg, slug, cid)[0]:
            if damaged(t):
                continue
            n, _ = HT.height_of(HT.own_rows(cfg, t, k), d)
            if n >= 2:
                bd, text = HT.standing(cfg, t, k)
                r = HT.recall_now(cfg, t, k)[0] if bd != "missed" else None
                key = (worst(bd), r if r is not None else -1)    # STANDING_ORDER is worst first
                if best is None or key > best["key"]:
                    best = {"from": f"{t}/{k}", "height": n, "label": HT.LEVELS[n], "band": bd, "text": text,
                            "key": key}
        if best:
            best.pop("key")
        held = []
        for t, k in slices(cfg, slug, cid):
            if damaged(t):
                continue
            kc = L.load_state(cfg, t)["concepts"][k]
            kd = L.question_depth(cfg, t, kc, "practice")
            n, _ = HT.height_of(HT.own_rows(cfg, t, k), kd)
            if n >= 2:
                bd, text = HT.standing(cfg, t, k)
                passed = L.get_key(L.load_config(cfg, t), "complete")
                held.append({"topic": t, "concept": k, "height": n, "label": HT.LEVELS[n], "depth": kd,
                             "band": bd, "text": text, "passed": str(passed) if passed else None})
        if here >= 2:
            status, grey = "held here", own_band
        elif best:
            status, grey = "covered", best["band"]
        elif held:
            status, grey = "partial", min((h["band"] for h in held), key=worst)
        elif own_band == "missed":
            status, grey = "not held", "missed"
        else:
            status, grey = "not held", ""
        counts[status] += 1
        if grey and status in ("covered", "partial"):
            borrowed[grey] += 1
        rows.append({"concept": cid, "name": c.get("name", cid), "depth": d, "status": status, "band": grey or None,
                     "here": {"height": here, "label": HT.LEVELS[here], "band": own_band, "text": own_text},
                     "covered": best, "parts_held": held, "peers": peers.get(cid, []),
                     "action": "re-teach" if grey == "missed" else "re-check" if grey in ("faded", "UNMEASURED")
                     else None})
    return {"topic": slug, "lines": rows, "counts": counts, "linked": len(edges_here),
            "borrowed": {k: v for k, v in borrowed.items() if v}, "problems": problems,
            "code": NOT_EVALUABLE if problems else OK}


def lens_lines(d) -> list:
    out = []
    for r in d["lines"]:
        h, dp = r["here"], r["depth"]
        parts = [f"here {h['label']}" + (f" ({h['text']})" if h["height"] >= 2 or h["band"] == "missed" else "")]
        b = r["covered"]
        if b:
            parts.append(f"covered from {b['from']} ({b['label']} at {dp}; {b['text']}; still asked here)")
        if r["parts_held"]:
            parts.append("; ".join(f"{p['topic']} part held ({p['label']} at {p['depth']}; {p['text']}"
                                   + (f"; {p['topic']} passed {p['passed']}" if p["passed"] else "") + ")"
                                   for p in r["parts_held"]) + f"; the rest UNMEASURED at {dp}")
        if r["peers"]:
            parts.append(", ".join(f"{p['rel']} {p['topic']}/{p['concept']}" for p in r["peers"]) + " (shown only)")
        if r["action"] == "re-teach":
            parts.append("re-teach it first")
        elif r["action"] == "re-check":
            parts.append("re-check it first")
        grey = r["band"]
        out.append(f"  [{r['status']}{', ' + grey if grey else ''}] {r['name']} ({dp}): " + "; ".join(parts))
    counts, slug = d["counts"], d["topic"]
    total = sum(counts.values())
    out.append(f"{slug}: {total} line(s): {counts['held here']} held here, {counts['covered']} covered through a link "
               f"(shown only, still asked), {counts['partial']} a lower slice held (the rest UNMEASURED), "
               f"{counts['not held']} not held yet")
    out.append(f"  links found so far: {d['linked']} line(s) of {total} linked to another topic. A map from use, "
               "never complete: an unlinked line says nothing about what you know from elsewhere (the first "
               "question finds out)")
    out.append("  key: heard = taught or answered with help; held = an unaided answer is holding; carried = two or "
               "more in a row over a week. (exam) is the question depth. fresh / fading / faded = predicted recall "
               "90%+ / 70-90% / under 70%; missed = the last answer was wrong; UNMEASURED = nothing to read")
    if counts["covered"] + counts["partial"]:
        out.append("  borrowed evidence now: " + ", ".join(f"{v} {k}" for k, v in d["borrowed"].items())
                   + " (predicted recall, default scheduler parameters: a prediction, not a measurement)")
    out += [f"NOT EVALUABLE: {p}" for p in d["problems"]]
    return out


def lens(cfg, slug, as_json=False) -> int:
    d = lens_data(cfg, slug)
    if as_json:
        H.print_json(d)
    else:
        print("\n".join(lens_lines(d)))
    return d["code"]


def _link(cfg, ns) -> int:
    if ns.retract:
        return retract(cfg, ns.a, ns.b, ns.why)
    return link(cfg, ns.a, ns.b, ns.why, ns.rel, ns.by)


def _links(cfg, ns) -> int:
    if ns.json and (ns.from_same or ns.confirm):
        raise UsageError("--json goes with the view, not --from-same or --confirm")
    if ns.from_same:
        return from_same(cfg, ns.apply)
    if ns.apply:
        raise UsageError("--apply goes with --from-same")
    if ns.confirm:
        return confirm(cfg, *ns.confirm)
    return show(cfg, ns.topic, ns.pending, ns.json)


def commands(groups) -> None:
    g = groups[""]
    a = g.add_parser("link", help="how a concept in one topic relates to one in another: contains (the higher "
                                  "level holds the lower as its slice), related (peers) or before (a sequence)")
    a.add_argument("a", help="topic/concept")
    a.add_argument("b", help="topic/concept")
    a.add_argument("--rel", choices=RELS, default="contains")
    a.add_argument("--why", default="", help="what the link rests on")
    a.add_argument("--by", choices=BY, default="learner", help="tutor: a proposal the learner confirms")
    a.add_argument("--retract", action="store_true", help="end every link between the two")
    a.set_defaults(run=_link)
    a = g.add_parser("links", help="every link between topics, confirmed and proposed (links.jsonl)")
    a.add_argument("topic", nargs="?")
    a.add_argument("--pending", action="store_true", help="only proposals waiting for the learner")
    a.add_argument("--confirm", nargs=2, metavar=("A", "B"), help="confirm a proposed link")
    a.add_argument("--from-same", action="store_true", help="propose links from shared `:: same:` keys")
    a.add_argument("--apply", action="store_true", help="with --from-same: write the proposals")
    a.add_argument("--json", action="store_true", help="print the same view as JSON, for scripts and assistants")
    a.set_defaults(run=_links)
    a = g.add_parser("lens", help="a topic through its links: each line held here, covered from a topic that "
                                  "holds it (still asked), or a lower slice's part held (the rest UNMEASURED)")
    a.add_argument("slug")
    a.add_argument("--json", action="store_true", help="print the same view as JSON, for scripts and assistants")
    a.set_defaults(run=lambda cfg, ns: lens(cfg, ns.slug, ns.json))
