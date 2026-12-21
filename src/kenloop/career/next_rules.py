"""The job-search rules for `next`, declared through the rules seam (kenloop.modules.rules): each
reads the context `next` builds and reports through `c.add`, and none writes state. Their places in
the order are anchored on the study rules (`after`), so `next` evaluates them where it always has."""
from __future__ import annotations

from ..core import home as H
from ..core import learn as L
from ..core.errors import Drifted, NotEvaluable
from . import demand as DM
from . import facts as F
from . import graduate as G
from . import jobs as J
from . import promote as PR
from . import roles as R
from . import seed as SD

_cl = H.cl


def _advance(cfg, slug, meta) -> list:
    """What moves a strong role forward: check it first if its coverage is
    missing or stale (tailor would refuse), else tailor, else mark applied."""
    try:
        cov = J.load_coverage(cfg, slug)
    except NotEvaluable:
        cov = None
    if cov is None or J.coverage_stale(cfg, slug, cov):
        return _cl("jobs", "check", slug)
    if meta.get("status") == "tailoring":
        return _cl("jobs", "status", slug, "applied")
    return _cl("jobs", "tailor", slug)


def _rule_deadline(c) -> None:
    cfg = c.cfg
    today = c.today
    roles = c.roles
    add = c.add
    # deadline
    hot = []
    for s, m in J.shortlist(cfg, roles):
        dl = J.days_to(m.get("deadline"), today)
        if dl is not None and 0 <= dl <= cfg.deadline_days:
            hot.append((dl, -(m.get("fit_score") or 0), s, m))
    if hot:
        dl, _nf, s, m = sorted(hot)[0]
        argv = _advance(cfg, s, m)
        add("deadline", "fired", f"{len(hot)} strong role(s) closing within {cfg.deadline_days}d", argv,
            f"{s}: deadline in {dl} day(s), fit {m.get('fit_score')}")
    else:
        add("deadline", "not fired", f"no role at fit >= {cfg.bar} closes within {cfg.deadline_days} day(s)")


def _rule_graduation(c) -> None:
    cfg = c.cfg
    tops = c.tops
    add = c.add
    # graduation
    grads, n_held, n_unwritable = [], 0, 0
    try:
        F.read(cfg)
        facts_err = ""
    except NotEvaluable as e:
        facts_err = str(e)
    for t in ([] if facts_err else tops):
        try:
            if not L.has_outlet(L.load_config(cfg, t), "career") and not PR.promoted(cfg, t):
                continue                    # a career topic, or an interest topic's promoted concepts
        except NotEvaluable:
            continue                        # a damaged promotions ledger is reported by graduate
        try:
            g = G.graduation(cfg, t)
        except (NotEvaluable, Drifted):
            continue
        n_held += len(g["held"])
        n_unwritable += len(g["unwritable"])
        if g["candidates"]:
            grads.append((-len(g["candidates"]), t))
    if facts_err:
        add("graduation", "not evaluable", f"what you hold is unknown: {facts_err}")
    elif grads:
        n, t = sorted(grads)[0]
        add("graduation", "fired", f"{sum(-g for g, _t in grads)} concept(s) ready", _cl("jobs", "graduate", t, "--emit"),
            f"{-n} concept(s) in {t} passed every graduation gate; paste them under ## Held in facts.md, then re-run jobs check")
    else:
        add("graduation", "not fired", (f"{n_held} concept(s) passed every gate, all already in facts.md" if n_held
                             else "no concept has passed every graduation gate")
            + (f"; {n_unwritable} mastered concept(s) cannot be written as a facts line (rename them; "
               "see `jobs graduate`)" if n_unwritable else ""))


def _rule_role(c) -> None:
    cfg = c.cfg
    roles = c.roles
    add = c.add
    # role
    sl = J.shortlist(cfg, roles)
    if sl:
        s, m = sl[0]
        argv = _advance(cfg, s, m)
        add("role", "fired", f"{len(sl)} role(s) at or above the bar", argv,
            f"{s}: fit {m.get('fit_score')}, coverage {m.get('coverage_pct', '-')}%")
    else:
        add("role", "not fired", f"no live role in the work queue at fit >= {cfg.bar}")


def _rule_seed(c) -> None:
    cfg = c.cfg
    upskill = c.upskill
    stale = c.stale
    up_err = c.up_err
    add = c.add
    # seed
    if upskill is None:
        add("seed", "not evaluable", up_err)
    else:
        planned = SD.planned_buckets(cfg)
        cands = [b for b in upskill["buckets"] if not SD.is_planned(b["name"], planned)
                 and b["name"] != DM.ACRONYM_BUCKET and b["demand"] >= cfg.min_bucket_demand]
        if cands:
            b = cands[0]
            add("seed", "fired", f"{len(cands)} unplanned bucket(s) at demand >= {cfg.min_bucket_demand}",
                _cl("plan", R.slugify(b["name"]), "--from-gap", b["name"]),
                f"demand {b['demand']}: " + ", ".join(i["term"] for i in b["items"][:4])
                + (" (upskill.json is stale; re-run jobs upskill)" if stale else ""))
        else:
            add("seed", "not fired", f"no unplanned bucket reaches demand {cfg.min_bucket_demand}")


def _rule_score(c) -> None:
    cfg = c.cfg
    roles = c.roles
    add = c.add
    # score
    q = J.needs_scoring(cfg, roles)
    if q:
        add("score", "fired", f"{len(q)} role(s) unscored", _cl("jobs", "score", q[0][0], "--fit", "N"),
            f"oldest found {q[0][1].get('found')}; fill scorecard.md first, then replace N", complete=False)
    else:
        add("score", "not fired", "every role is scored")


def rules() -> list:
    """[(name, fn, after)]: deadline right after integrity, graduation and role after question, seed and
    score after study (the order tests/test_structure.py freezes)."""
    return [("deadline", _rule_deadline, "integrity"), ("graduation", _rule_graduation, "question"),
            ("role", _rule_role, "graduation"), ("seed", _rule_seed, "study"), ("score", _rule_score, "seed")]
