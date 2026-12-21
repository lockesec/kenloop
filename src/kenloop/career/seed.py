"""Seeds from job demand: a study topic planned from a demand bucket (`plan --from-gap`),
and the study queue of buckets (`jobs gaps`). The core plans the topic; this picks what to
offer it and checks what you already hold.
"""
from __future__ import annotations

from ..core import home as H
from ..core import learn as L
from ..core.errors import NOT_EVALUABLE, OK, NotEvaluable, UsageError
from ..core.names import slugify
from . import demand as DM
from . import facts as F


def plan(cfg, slug, title=None, goal=None, from_gap=None, top=None, force=False, career=False) -> int:
    """`plan`: a topic studied for its own sake; with --career one that may graduate into
    facts.md; with --from-gap one seeded from a demand bucket (which implies --career)."""
    outlets = ("career",) if career or from_gap else ()
    if not from_gap:
        return L.plan(cfg, slug, title, goal, force=force, outlets=outlets)
    L.check_slug(slug)
    data, stale = DM.load(cfg)                 # validate before creating anything
    names = [b["name"] for b in data["buckets"]]
    if from_gap not in names:
        raise UsageError(f"no bucket {from_gap!r} in {cfg.upskill.name} (buckets: {'; '.join(names) or 'none'})")
    bucket = next(b for b in data["buckets"] if b["name"] == from_gap)
    if stale:
        H.warn(f"{cfg.upskill.name} is stale; re-run `{H.PROG} jobs upskill`")
    items = [(it["term"], f"wanted by {it['count']} role(s)")
             for it in [i for i in bucket["items"] if not i["noise"]][: top or None]]
    facts = F.read(cfg)
    return L.plan(cfg, slug, title, goal, origin=from_gap, seed=L.Seed(slugify(from_gap), items),
                  force=force, outlets=outlets, is_known=lambda term: F.holds(term, facts))


def planned_buckets(cfg) -> set:
    """Buckets a career topic was seeded from (topic.json `origin`). A topic's slug alone never
    claims a bucket. Damaged topics are skipped here; next and doctor report them."""
    out = set()
    for t in L.topics(cfg):
        try:
            conf = L.load_config(cfg, t)
        except NotEvaluable:
            continue
        if L.has_outlet(conf, "career") and conf.get("origin"):
            out.add(conf["origin"])
    return out


def is_planned(bucket_name, planned) -> bool:
    return bucket_name in planned


def gaps_data(cfg) -> dict:
    """The demand buckets from upskill.json, most demand first, each marked planned or not, and
    the one to plan next: as data. Raises NotEvaluable when upskill.json is absent or damaged."""
    try:
        data, stale = DM.load(cfg)
    except NotEvaluable as e:
        if cfg.upskill.exists():
            raise
        raise NotEvaluable(f"{e} (0 role(s) analysed, 0 demand bucket(s) measured)") from e
    planned = planned_buckets(cfg)
    n_roles = data.get("roles_analyzed", 0)
    buckets = [{"name": b["name"], "demand": b["demand"], "planned": is_planned(b["name"], planned),
                "items": [{"term": it["term"], "demand": it["demand"], "count": it["count"], "noise": it["noise"]}
                          for it in b["items"]]}
               for b in data["buckets"]] if n_roles else []
    top = next((b for b in buckets if b["demand"] > 0 and not b["planned"] and b["name"] != DM.ACRONYM_BUCKET), None)
    suggest = {"bucket": top["name"], "argv": [H.PROG, "plan", slugify(top["name"]), "--from-gap", top["name"]]} if top else None
    return {"source": cfg.upskill.name, "stale": stale, "roles": n_roles, "buckets": buckets, "suggest": suggest,
            "code": OK if n_roles else NOT_EVALUABLE}


def gaps_lines(d) -> list:
    if not d["roles"]:
        return [f"NOT EVALUABLE gaps: 0 role(s) analysed in {d['source']}, so no demand has been measured; "
                f"check a role (`{H.PROG} jobs check SLUG`) and re-run `{H.PROG} jobs upskill`"]
    out = [f"gaps: {len(d['buckets'])} demand bucket(s) from {d['roles']} role(s)"]
    for b in d["buckets"]:
        out.append(f"{b['demand']:7.2f}  {b['name']}  {'planned' if b['planned'] else ''}")
        for it in b["items"][:6]:
            out.append(f"           {it['term']} ({it['demand']}, {it['count']} role(s))" + (" ignored" if it["noise"] else ""))
    if d["suggest"]:
        _, _, slug, _, name = d["suggest"]["argv"]
        out.append(f"suggest: {H.PROG} plan {slug} --from-gap \"{name}\"")
    return out


def gaps(cfg, as_json=False) -> int:
    d = gaps_data(cfg)
    if d["stale"]:
        H.warn(f"{d['source']} is older than your roles or facts; re-run `{H.PROG} jobs upskill`")
    if as_json:
        H.print_json(d)
    else:
        print("\n".join(gaps_lines(d)))
    return d["code"]
