"""A stdio MCP server that exposes a fixed set of `ken` verbs to an assistant.

stdlib only. It runs the installed `ken` command with an argv list (shell=False). Of the
package it imports only the home resolver (so it and `ken` name the same home: $KENLOOP_HOME, then
the XDG data dir, from the environment the server was started with) and the version string; every
verb runs in `ken` itself. The contract, short form:

  * a fixed verb allowlist; no free-form command, flag or path;
  * every value is validated first; a value that starts with "-" is refused;
  * the one path argument (a resume for check-claims) must be relative, with no ".." part,
    and must RESOLVE inside the home (symlinks followed); ken runs from the home, so a file
    in the launching directory can never be read in its place;
  * text values refuse control and line-separator characters (U+2028 and kin would forge
    lines in the tutor log, which ken reads with splitlines);
  * ken's own exit codes are answers: 0 ok, 1 findings or refused, 2 NOT EVALUABLE,
    3 drift; 64 (usage: an unknown topic or concept, a malformed call) sets isError, so a
    model never reads a call that did nothing as done; anything else, a death by signal or
    a traceback is a tool error that carries the output; a timeout or a missing `ken` is
    NOT EVALUABLE;
  * output is clipped, so a long board cannot flood the context;
  * no exception ends the server: a bad call answers -32603 and it keeps serving.

Register it with Claude Code (user scope, once):  claude mcp add kenloop -- ken-mcp
Why it exists: tutors and coding sessions drove `ken` through a shell, where a value
starting with "--" or holding quotes broke the call, and a full board flooded the context.
"""
from __future__ import annotations

import json
import datetime
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import unicodedata
from pathlib import Path

#: Bidirectional overrides and isolates: they reorder what a screen shows. The same set as
#: kenloop.core.text.BIDI (copied, not imported: the server keeps its fence its own; a test pins them equal).
_BIDI = re.compile("[\u202a-\u202e\u2066-\u2069]")
#: kenloop.core.text.HIDDEN, the same way: invisible characters that can carry hidden text.
_HIDDEN = re.compile("[\u200b\u2060-\u2064\ufeff\U000e0000-\U000e007f]")

SUPPORTED = ("2025-11-25", "2025-06-18", "2025-03-26")
MAX_MESSAGE = 1 << 20
def _env_number(name, default, lo, hi, kind=float):
    """A numeric setting from the environment, held to [lo, hi]; anything else (text, nan, inf, a
    negative) falls back to the default rather than clipping output wrongly or failing at import
    (MAX_OUTPUT=-5 sliced every answer, TIMEOUT=nan loaded)."""
    raw = os.environ.get(name, "").strip()
    try:
        v = kind(float(raw)) if raw else default
    except (ValueError, OverflowError):
        return default
    if isinstance(v, float) and not math.isfinite(v):
        return default
    return v if lo <= v <= hi else default


MAX_OUTPUT = _env_number("KENLOOP_MCP_MAX_OUTPUT", 24 * 1024, 1024, 4 << 20, int)
MAX_TEXT = 2000
TIMEOUT = _env_number("KENLOOP_MCP_TIMEOUT", 60.0, 1.0, 3600.0)

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
CONCEPT = re.compile(r"^[a-z0-9][a-z0-9._-]{0,99}(?::[a-z0-9][a-z0-9._-]{0,199})?$")
ROLE = re.compile(r"^[a-z0-9][a-z0-9-]{0,199}$")
RESULTS = ("ok", "partial", "miss")
# dialogue is graded by a rubric this tool does not take, and a taught row goes through ken_taught: the
# schema never advertises a mode that always fails or bypasses the teaching row
MODES = ("practice", "exam", "diagnose", "learn", "predict")
LANES = ("career", "interest")
GAP_KINDS = ("step", "notation", "example", "order", "unverified", "misread", "process", "other")
BY = ("tutor", "learner")
INTENTS = ("understand", "pass")
COUNTS = ("minutes", "chunks", "acts", "why", "what", "woven", "digressions")
EXPLORE_KINDS = ("paper", "problem", "open")
DISTANCES = ("near", "far")
OUTCOMES = ("unused", "landed", "extended")
WHERE = ("session", "printout")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SUBJECT = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
CONFIDENCE = ("low", "med", "high")
QTYPES = ("recall", "applied", "edge", "comparison", "debugging", "pbq")
ETYPES = ("term-confusion", "concept-conflation", "wrong-scope", "detail-slip", "misapplication", "other")
DEPTHS = ("exam", "mechanism", "first-principles")
TIERS = ("beginner", "intermediate", "advanced", "landscape")
KNOWLEDGE = ("concept", "practical", "mixed")
SETTING_KEYS = ("intent", "depth", "level", "knowledge")
LABELS = {0: "ok", 1: "findings or refused (an answer, not a tool failure)",
          2: "NOT EVALUABLE: ken could not look; this is not a pass",
          3: "DRIFT: the record disagrees with its log",
          64: "usage error: the call did nothing (an unknown topic or concept, or malformed)"}


def study_home() -> Path:
    """The home ken itself would use ($KENLOOP_HOME, then XDG, then the default): the server passes
    it to ken explicitly and runs ken from it, so the two can never disagree about where it is."""
    from .core.home import resolve_home
    return resolve_home()[0]


CRASH = re.compile(r"^(?:ken: internal error, result NOT EVALUABLE:|Traceback \(most recent call last\):$)", re.M)


class Refused(Exception):
    """An argument the server will not pass on."""


def _str(a, name, required=True):
    v = a.get(name)
    if v is None:
        if required:
            raise Refused(f"missing argument: {name}")
        return None
    if not isinstance(v, str):
        raise Refused(f"{name} must be a string")
    try:
        v.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(f"{name} holds text that is not valid Unicode (a lone surrogate)") from None
    return v


def _ident(a, name, rx, what, required=True):
    v = _str(a, name, required)
    if v is None:
        return None
    if not rx.fullmatch(v):
        raise Refused(f"{name} {v[:60]!r} is not a valid {what}")
    return v


def _choice(a, name, allowed, required=False):
    v = _str(a, name, required)
    if v is not None and v not in allowed:
        raise Refused(f"{name} must be one of {', '.join(allowed)}")
    return v


def _text(a, name, required=True):
    v = _str(a, name, required)
    if v is None:
        return None
    if not v.strip():
        raise Refused(f"{name} is empty")
    if v.lstrip().startswith("-"):
        raise Refused(f"{name} starts with '-'")
    if any(unicodedata.category(c) in ("Cc", "Zl", "Zp") for c in v) or _BIDI.search(v) or _HIDDEN.search(v):
        raise Refused(f"{name} contains a control, line-separator, bidirectional or invisible character")
    if len(v) > MAX_TEXT:
        raise Refused(f"{name} is longer than {MAX_TEXT} characters")
    return v


def _bool(a, name):
    v = a.get(name)
    if v is None:
        return False
    if not isinstance(v, bool):
        raise Refused(f"{name} must be true or false")
    return v


def _int(a, name, lo, hi):
    v = a.get(name)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise Refused(f"{name} must be an integer from {lo} to {hi}")
    return v


def _texts(a, name, most):
    v = a.get(name)
    if v is None:
        return []
    if not isinstance(v, list) or len(v) > most:
        raise Refused(f"{name} must be a list of at most {most} strings")
    return [_text({name: x}, name) for x in v]


def _relpath(a, name):
    v = _str(a, name)
    if (not v or v.startswith(("/", "~", "-")) or "\\" in v or "\x00" in v
            or any(unicodedata.category(c) in ("Cc", "Zl", "Zp") for c in v) or _BIDI.search(v) or _HIDDEN.search(v)):
        # a line break echoed back in ken's error text could start a line that reads as a crash
        raise Refused(f"{name} must be a relative path inside the study home")
    if any(part in ("", "..") for part in v.split("/")):
        raise Refused(f"{name} may not hold an empty or '..' part")
    home = study_home().resolve()
    try:
        (home / v).resolve().relative_to(home)
    except ValueError:
        raise Refused(f"{name} resolves outside the study home (a symlink?)") from None
    return str(home / v)


# --- the verbs ---------------------------------------------------------------------------

def b_next(a):
    # every other tool names a topic `slug`; `topic` stays as the first name
    if a.get("slug") is not None and a.get("topic") is not None:
        raise Refused("slug and topic name the same thing: pass one")
    t = _ident(a, "slug", SLUG, "topic slug", required=False) or _ident(a, "topic", SLUG, "topic slug", required=False)
    lane = _choice(a, "lane", LANES)
    if t and lane:
        raise Refused("a topic is in one lane already: pass slug or lane, not both")
    return (["next"] + ([lane] if lane else []) + (["--topic", t] if t else [])
            + (["--candidates"] if _bool(a, "candidates") else []) + (["--json"] if _bool(a, "json") else []))


def b_session(a):
    t = _ident(a, "slug", SLUG, "topic slug", required=False)
    return (["session"] + ([t] if t else []) + (["--brief"] if _bool(a, "brief") else [])
            + (["--json"] if _bool(a, "json") else []))


def b_board(a):
    return ["board"] + (["--json"] if _bool(a, "json") else [])


def b_due(a):
    t = _ident(a, "slug", SLUG, "topic slug", required=False)
    lane = _choice(a, "lane", LANES)
    if t and lane:
        raise Refused("a topic is in one lane already: pass slug or lane, not both")
    limit = _int(a, "limit", 1, 500)
    warm = _int(a, "warmup", 1, 20)
    if warm and not t:
        raise Refused("warmup picks for one topic: pass slug")
    return (["due"] + ([t] if t else []) + (["--lane", lane] if lane else [])
            + (["--limit", str(limit)] if limit else []) + (["--warmup", str(warm)] if warm else [])
            + (["--json"] if _bool(a, "json") else []))


def b_mastery(a):
    return ["mastery", _ident(a, "slug", SLUG, "topic slug")] + (["--json"] if _bool(a, "json") else [])


def b_talk(a):
    c = _ident(a, "concept", CONCEPT, "concept id", required=False)
    return (["talk", _ident(a, "slug", SLUG, "topic slug")] + ([c] if c else [])
            + (["--protocol"] if _bool(a, "protocol") else []))


def b_cert_exam(a):
    argv = ["cert", "exam", _ident(a, "slug", SLUG, "topic slug")]
    n = a.get("n")
    if n is not None:
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 200:
            raise Refused("n must be an integer from 1 to 200")
        argv += ["--n", str(n)]
    return argv


def b_notes(a):
    t = _ident(a, "slug", SLUG, "topic slug", required=False)
    return ["notes"] + ([t] if t else [])


def b_doctor(a):
    return ["doctor"] + (["--study"] if _bool(a, "study") else []) + (["--json"] if _bool(a, "json") else [])


def b_jobs_board(a):
    return ["jobs", "board"]


def b_jobs_show(a):
    return ["jobs", "show", _ident(a, "slug", ROLE, "role slug")]


def b_jobs_check_claims(a):
    return (["jobs", "check-claims", _relpath(a, "resume")] + (["--acronyms"] if _bool(a, "acronyms") else [])
            + (["--json"] if _bool(a, "json") else []))


def b_record(a):
    argv = ["record", _ident(a, "slug", SLUG, "topic slug"), _ident(a, "concept", CONCEPT, "concept id"),
            _choice(a, "result", RESULTS, required=True)]
    for name, allowed in (("mode", MODES), ("confidence", CONFIDENCE), ("qtype", QTYPES), ("etype", ETYPES)):
        v = _choice(a, name, allowed)
        if v:
            argv += [f"--{name}", v]
    note = _text(a, "note", required=False)
    if note:
        argv += ["--note", note]
    if _bool(a, "guess"):
        argv.append("--guess")
    # what the answer leaned on: without these a hinted or looked-up answer could only be recorded as
    # an unaided one, full credit (ken-climb says to pass the hint depth)
    hint = _int(a, "hint_depth", 0, 4)
    if hint:
        argv += ["--hint-depth", str(hint)]
    if _bool(a, "lookup"):
        argv.append("--lookup")
    piece = _text(a, "piece", required=False)
    if piece:
        argv += ["--piece", piece]
    depth = _choice(a, "depth", DEPTHS)
    if depth:
        argv += ["--depth", depth]
    before = _text(a, "before", required=False)
    if before:
        argv += ["--before", before]
    return argv


def b_taught(a):
    argv = ["taught", _ident(a, "slug", SLUG, "topic slug"), _ident(a, "concept", CONCEPT, "concept id")]
    note = _text(a, "note", required=False)
    depth = _choice(a, "depth", DEPTHS)
    return (argv + (["--note", note] if note else []) + (["--depth", depth] if depth else [])
            + (["--overview"] if _bool(a, "overview") else []))


def b_note(a):
    text = _text(a, "text")
    if _bool(a, "learner"):
        if a.get("slug") is not None:
            raise Refused("a learner note names no topic: pass slug or learner, not both")
        return ["note", "--learner", text]
    return ["note", _ident(a, "slug", SLUG, "topic slug"), text]


def b_close(a):
    argv = ["close", _ident(a, "slug", SLUG, "topic slug")]
    for t in _texts(a, "three", 3):
        argv += ["--three", t]
    for k in ("fuzzy", "perceived"):
        v = _text(a, k, required=False)
        if v:
            argv += [f"--{k}", v]
    ideas = a.get("ideas")
    if ideas is not None:
        if not isinstance(ideas, list) or len(ideas) > 50:
            raise Refused("ideas must be a list of at most 50 concept ids")
        for i in ideas:
            argv += ["--idea", _ident({"ideas": i}, "ideas", CONCEPT, "concept id")]
    for k in COUNTS:
        n = _int(a, k, 0, 1000)
        if n is not None:
            argv += [f"--{k}", str(n)]
    if len(argv) == 2:
        # a close with nothing in it still appends a row (review F3): an early or repeated call
        # would leave empty sessions behind
        raise Refused("a close with nothing in it: give three, fuzzy, perceived, ideas or a count")
    return argv


def b_gap(a):
    concept = a.get("concept")
    cid = "-" if concept == "-" else _ident(a, "concept", CONCEPT, "concept id (or '-' for the session)")
    argv = ["gap", _ident(a, "slug", SLUG, "topic slug"), cid, _text(a, "text")]
    kind, by = _choice(a, "kind", GAP_KINDS), _choice(a, "by", BY)
    return argv + (["--kind", kind] if kind else []) + (["--by", by] if by else [])


def b_gaps(a):
    t = _ident(a, "slug", SLUG, "topic slug", required=False)
    if _bool(a, "review") and _bool(a, "json"):      # refused here, before ken is run, as ken refuses it
        raise Refused("json is for the gaps view; review prints the tutor's steps: pass one, not both")
    return (["gaps"] + ([t] if t else []) + (["--review"] if _bool(a, "review") else [])
            + (["--json"] if _bool(a, "json") else []))


def b_focus(a):
    target = _str(a, "target", required=False)
    if target is not None and target not in ("career", "interest", "auto") and not SLUG.fullmatch(target):
        raise Refused("target must be a topic slug, career, interest or auto")
    why = _text(a, "why", required=False)
    if why and target is None:
        raise Refused("why goes with a target: it says why you are pivoting")
    return ["focus"] + ([target] if target else []) + (["--why", why] if why else [])


def b_foundations(a):
    c = _ident(a, "concept", CONCEPT, "concept id", required=False)
    scaffold = _bool(a, "scaffold")
    if scaffold and not c:
        raise Refused("scaffold writes one concept's foundations note: pass concept")
    return ["foundations", _ident(a, "slug", SLUG, "topic slug")] + ([c] if c else []) + (["--scaffold"] if scaffold else [])


def b_settings(a):
    argv = ["settings", _ident(a, "slug", SLUG, "topic slug")]
    clear = a.get("clear")
    clears = [clear] if isinstance(clear, str) else clear    # one key, or a list of them, as --clear repeats
    if clears is not None:
        if not isinstance(clears, list) or not clears or len(clears) > len(SETTING_KEYS):
            raise Refused(f"clear must be one of {', '.join(SETTING_KEYS)}, or a list of them")
        for k in clears:
            _choice({"clear": k}, "clear", SETTING_KEYS, required=True)
            if a.get(k) is not None:
                # ken clears first, then sets: the clear would be dropped and the call read ok (review F1)
                raise Refused(f"clear {k} and set {k} in one call: pass one")
    for name, flag, allowed in (("intent", "--intent", INTENTS), ("depth", "--depth", DEPTHS),
                                ("level", "--level", TIERS), ("knowledge", "--knowledge", KNOWLEDGE),
                                ("keep_studying", "--keep-studying", ("on", "off"))):
        v = _choice(a, name, allowed)
        if v:
            argv += [flag, v]
    for k in dict.fromkeys(clears or []):
        argv += ["--clear", k]
    return argv


def b_print(a):
    argv = ["print", _ident(a, "slug", SLUG, "topic slug")]
    scaffold = _choice(a, "scaffold", ("sheet", "session"))
    subject = _ident(a, "subject", SUBJECT, "subject (lowercase letters, digits, '-')", required=False)
    if scaffold:
        argv += ["--scaffold", scaffold]
    if subject:
        argv += ["--subject", subject]
    if _bool(a, "pdf"):
        argv.append("--pdf")
    if _bool(a, "all"):
        argv.append("--all")
    return argv


def b_regrade(a):
    argv = ["regrade", _ident(a, "slug", SLUG, "topic slug"), _ident(a, "concept", CONCEPT, "concept id"),
            _choice(a, "result", RESULTS, required=True), "--why", _text(a, "why")]
    by = _choice(a, "by", BY)
    on = _ident(a, "on", DATE, "date (YYYY-MM-DD)", required=False)
    if on:
        try:
            datetime.date.fromisoformat(on)
        except ValueError:
            raise Refused(f"on {on!r} is not a calendar date") from None
    n = _int(a, "n", 1, 100)
    piece = _text(a, "piece", required=False)
    return (argv + (["--by", by] if by else []) + (["--on", on] if on else [])
            + (["--n", str(n)] if n else []) + (["--piece", piece] if piece else []))


# What each argument means, for a model choosing values: a property with no description of its own
# takes the one here (tests/test_mcp_server.py checks every advertised property has one).
PROP_DOC = {
    "slug": "topic slug, as `ken board` lists it (for ken_jobs_show: the role slug)",
    "topic": "older name for slug",
    "concept": "concept id inside the topic, e.g. 1-general:1-dot-4-hashing",
    "lane": "career (topics with a job outlet) or interest (studied for their own sake)",
    "candidates": "also list the runner-up suggestions",
    "brief": "leave the learner profile text out",
    "limit": "at most this many rows",
    "warmup": "how many due concepts to pick to open a session on this topic (4 is usual)",
    "study": "check only the study record, not roles, resumes or facts.md",
    "protocol": "the reasoning protocol for a graded dialogue",
    "json": "the same view as one JSON document (the fields docs/commands.md lists) instead of text",
    "n": "how many (ken_cert_exam: questions to draw; ken_regrade: which answer that day, 1 = first)",
    "resume": "resume file, relative to the study home",
    "acronyms": "also check acronyms",
    "result": "ok, partial or miss, as the learner answered unaided",
    "mode": "practice, exam, diagnose, learn (a check inside teaching, no credit), predict (a guess before an "
            "explanation, never credited; pass before)",
    "before": "with mode predict: what the learner guessed before the explanation",
    "confidence": "how sure the learner said they were before the answer was checked",
    "qtype": "question type; pbq is a hands-on, scenario item",
    "etype": "what kind of error a miss or partial was",
    "note": "free text kept with the row",
    "guess": "the learner said it was a guess: recorded, no unaided credit",
    "hint_depth": "how many hint rungs were given before the answer (0 = none); a hinted answer earns "
                  "no unaided credit",
    "lookup": "the learner looked something up to answer: no unaided credit",
    "piece": "the part of the concept the answer lacked or got wrong",
    "depth": "exam, mechanism or first-principles (ken_record: how deep the question went; ken_taught: how deep "
             "it was taught; ken_settings: the topic's setting)",
    "overview": "this was the wide pass: the whole idea, its pieces named",
    "text": "the note or gap, in plain words",
    "learner": "a note about the learner across topics, not one topic",
    "three": "up to three things the learner recalls from the session, in their own words",
    "fuzzy": "the one thing that is still fuzzy; the next session opens on it",
    "perceived": "how much the learner feels they learned: 1-5 or words",
    "ideas": "the ideas the session covered",
    "kind": "what the teaching got wrong",
    "by": "who said so: tutor or learner",
    "review": "list each gap for review",
    "target": "a topic slug, career, interest or auto; empty shows the current focus",
    "why": "the reason, in plain words",
    "scaffold": "write the template (ken_foundations: the concept's note; ken_print: sheet or session)",
    "intent": "understand (learn it) or pass (an exam)",
    "level": "the field's tier this topic sits at",
    "knowledge": "concept (what and why), practical (doing it) or mixed",
    "clear": "setting(s) to clear back to the default",
    "keep_studying": "on: a topic whose exam is passed stays in study",
    "subject": "a second sitting the same day: what it was about",
    "pdf": "also render PDF",
    "all": "render every page, even unchanged ones",
    "on": "the day the answer was given (YYYY-MM-DD); default today",
}
_COUNT_DOC = {"minutes": "minutes studied", "chunks": "chunks taught", "acts": "learner acts (answers, "
              "explanations)", "why": "why-questions the learner asked", "what": "what-questions the learner "
              "asked", "woven": "links the learner made to other ideas", "digressions": "digressions taken"}


def _end_ref(a, name):
    v = _str(a, name)
    t, _, c = v.partition("/")
    if not (SLUG.fullmatch(t) and CONCEPT.fullmatch(c)):
        raise Refused(f"{name} {v[:60]!r} is not a topic/concept")
    return v


EXPLORE_DOC = {
    "title": "what the conversation was about, one line",
    "kind": "paper (picked apart), problem (broken down) or open (back-and-forth)",
    "source": "urls, DOIs or arXiv ids the conversation drew on",
    "explored": "what it covered, one line",
    "question": "questions it raised: the open threads",
    "hole": "holes found in a claim along the way, the tutor's own included",
    "adjusted": "the claim as it stands after the holes",
    "file": "the entry's note, a path relative to the study home (e.g. curiosity/2026-12-10-topic.md)",
    "stuck": "the learner's what-stuck line, if already written (never scored)",
    "id": "the curiosity entry's number (ken_explore_list)",
    "text": "the learner's what-stuck line, in their words",
    "mapping": "one sentence of what the entry and the concept share underneath; the gate of a bridge",
    "distance": "near: the same field as the concept; far: another field",
    "by": "who proposed the bridge (default tutor)",
    "bid": "the bridge's number (ken_explore_bridges)",
    "outcome": "unused (did not connect), landed (the answer used the mapping) or extended (taken further)",
    "where": "where the bridge was offered: session (default) or printout",
    "note": "what happened, one line",
    "all": "faded bridges too",
    "json": "the record as JSON",
}


def _xs(props, required=()):
    return _schema({k: (v if "description" in v else {**v, "description": EXPLORE_DOC[k]}) if k in EXPLORE_DOC else v
                    for k, v in props.items()}, required)


def b_explore_new(a):
    argv = ["explore", "new", _text(a, "title")]
    kind = _choice(a, "kind", EXPLORE_KINDS)
    argv += ["--kind", kind] if kind else []
    for k, most in (("source", 20), ("question", 20), ("hole", 20)):
        for v in _texts(a, k, most):
            argv += [f"--{k}", v]
    for k in ("explored", "adjusted", "stuck"):
        v = _text(a, k, required=False)
        argv += [f"--{k}", v] if v else []
    if a.get("file") is not None:
        _relpath(a, "file")                     # refused outside the home; ken stores it as given
        argv += ["--file", a["file"]]
    return argv


def b_explore_stuck(a):
    return ["explore", "stuck", str(_int(a, "id", 1, 10**6) or _need("id")), _text(a, "text")]


def b_explore_bridge(a):
    argv = ["explore", "bridge", str(_int(a, "id", 1, 10**6) or _need("id")), _end_ref(a, "concept"),
            "--mapping", _text(a, "mapping"), "--distance", _choice(a, "distance", DISTANCES, required=True)]
    by = _choice(a, "by", BY)
    return argv + (["--by", by] if by else [])


def b_explore_used(a):
    argv = ["explore", "used", str(_int(a, "bid", 1, 10**6) or _need("bid")),
            _choice(a, "outcome", OUTCOMES, required=True)]
    where, note = _choice(a, "where", WHERE), _text(a, "note", required=False)
    return argv + (["--where", where] if where else []) + (["--note", note] if note else [])


def b_explore_list(a):
    return ["explore", "list"] + (["--json"] if _bool(a, "json") else [])


def b_explore_pairs(a):
    return ["explore", "pairs"] + (["--json"] if _bool(a, "json") else [])


def b_explore_bridges(a):
    t = _ident(a, "slug", SLUG, "topic slug", required=False)
    return (["explore", "bridges"] + ([t] if t else []) + (["--all"] if _bool(a, "all") else [])
            + (["--json"] if _bool(a, "json") else []))


def _need(name):
    raise Refused(f"missing argument: {name}")


def _schema(props, required=()):
    props = {k: (v if "description" in v or k not in PROP_DOC else {**v, "description": PROP_DOC[k]})
             for k, v in props.items()}
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


_S, _B = {"type": "string"}, {"type": "boolean"}
_LIST = {"type": "array", "items": {"type": "string"}}


def _count(lo=0, hi=1000):
    return {"type": "integer", "minimum": lo, "maximum": hi}


def _enum(values):
    return {"type": "string", "enum": list(values)}


TOOLS = {
    "ken_next": (b_next, "The single most useful thing to do now (ken next); with slug, what to do next inside "
                         "that topic's session (topic is the older name for slug). Read only.",
                 _schema({"slug": _S, "topic": _S, "lane": _enum(LANES), "candidates": _B, "json": _B})),
    "ken_session": (b_session, "Start a study session: settings, where the learner is, tutor notes, the mode line "
                               "and what to do next in one topic (ken session). With no slug: where every topic "
                               "stands, choosing nothing; ask the learner what they want to do. Read only.",
                    _schema({"slug": _S, "brief": _B, "json": _B})),
    "ken_board": (b_board, "Every topic: mastery and what is due (ken board). Read only.", _schema({"json": _B})),
    "ken_due": (b_due, "Reviews due today (ken due): every topic, or one topic (slug), or one lane. warmup N picks the N "
                       "of one topic to open a session with, most likely forgotten first. Read only.",
                _schema({"slug": _S, "lane": _enum(LANES), "limit": _count(1, 500), "warmup": _count(1, 20), "json": _B})),
    "ken_mastery": (b_mastery, "Badges per concept of one topic, with calibration and exam coverage (ken mastery). "
                               "Read only.", _schema({"slug": _S, "json": _B}, ["slug"])),
    "ken_talk": (b_talk, "What is known about one concept and how the learner's reasoning on it has gone "
                         "(ken talk); protocol prints the graded-dialogue method. Read only.",
                 _schema({"slug": _S, "concept": _S, "protocol": _B}, ["slug"])),
    "ken_cert_exam": (b_cert_exam, "Draw a practice exam from a topic's question bank, across domains by size "
                                   "(ken cert exam). Read only: record each graded answer with ken_record.",
                      _schema({"slug": _S, "n": {"type": "integer", "minimum": 1, "maximum": 200}}, ["slug"])),
    "ken_notes": (b_notes, "Every note the tutor has written - printouts, foundations, reading notes, "
                           "dialogues - by topic and kind, newest first, with paths (ken notes). Read only; "
                           "the learner reads them all from <home>/notes/index.html.",
                  _schema({"slug": _S})),
    "ken_doctor": (b_doctor, "Health of the study home and its sidecars (ken doctor; no --fix); study leaves the job search "
                               "out. Read only.", _schema({"study": _B, "json": _B})),
    "ken_jobs_board": (b_jobs_board, "Every tracked role in one table (ken jobs board). Read only.", _schema({})),
    "ken_jobs_show": (b_jobs_show, "One role's record (ken jobs show). Read only.", _schema({"slug": _S}, ["slug"])),
    "ken_jobs_check_claims": (b_jobs_check_claims, "Every term a resume states must be held in facts.md "
                                                   "(ken jobs check-claims). resume is a path relative to the "
                                                   "study home. Read only.",
                              _schema({"resume": _S, "acronyms": _B, "json": _B}, ["resume"])),
    "ken_record": (b_record, "Record one graded attempt on a concept (ken record). Writes the learner's log. "
                             "hint_depth (0-4) and lookup say what the answer leaned on: pass them, or a "
                             "hinted answer is credited as unaided. A taught concept goes through ken_taught.",
                   _schema({"slug": _S, "concept": _S, "result": _enum(RESULTS), "mode": _enum(MODES),
                            "confidence": _enum(CONFIDENCE), "qtype": _enum(QTYPES), "etype": _enum(ETYPES),
                            "note": _S, "guess": _B, "hint_depth": _count(0, 4), "lookup": _B, "piece": _S,
                            "depth": _enum(DEPTHS), "before": _S}, ["slug", "concept", "result"])),
    "ken_taught": (b_taught, "Record that a concept was taught today: no credit, first cold recall tomorrow "
                             "(ken taught). Writes the learner's log.",
                   _schema({"slug": _S, "concept": _S, "note": _S, "depth": _enum(DEPTHS), "overview": _B},
                           ["slug", "concept"])),
    "ken_note": (b_note, "A dated tutor note on how the learner learns, per topic or (learner) across topics "
                         "(ken note). Prose, never evidence. Writes tutor.md or learner.md.",
                 _schema({"slug": _S, "text": _S, "learner": _B}, ["text"])),
    "ken_close": (b_close, "The one-minute close of a study session (ken close): up to three things from memory "
                           "in the learner's words, the fuzzy one (the next session opens on it), how much they "
                           "feel they learned (1-5 or words), the ideas covered, and the tutor's counts. Writes "
                           "sessions.jsonl; never evidence.",
                  _schema({"slug": _S, "three": _LIST, "fuzzy": _S, "perceived": _S, "ideas": _LIST,
                           **{k: {**_count(), "description": "count of " + _COUNT_DOC[k]} for k in COUNTS}},
                          ["slug"])),
    "ken_gap": (b_gap, "A miss the teaching caused, counted against the tutor, not the learner (ken gap). "
                       "concept '-' when it is about the session. Writes tutor_gaps.jsonl.",
                _schema({"slug": _S, "concept": _S, "text": _S, "kind": _enum(GAP_KINDS), "by": _enum(BY)},
                        ["slug", "concept", "text"])),
    "ken_gaps": (b_gaps, "Tutor gaps by concept beside how many concepts were taught (ken gaps); review prints "
                         "the tutor's steps instead, so not with json. Read only.",
                 _schema({"slug": _S, "review": _B, "json": _B})),
    "ken_focus": (b_focus, "Pin what next points at: a topic slug, career, interest or auto (ken focus); with no "
                           "target, show the current focus. Writes focus.jsonl when a target is given.",
                  _schema({"target": _S, "why": _S})),
    "ken_foundations": (b_foundations, "The foundations notes of a topic, or one concept's; scaffold writes the "
                                       "concept's note from the template (ken foundations).",
                        _schema({"slug": _S, "concept": _S, "scaffold": _B}, ["slug"])),
    "ken_settings": (b_settings,
                     "Show a topic's settings, or set intent / depth / level / knowledge / keep_studying, or clear one "
                                 "(ken settings). Writes topic.json when a value is given.",
                     _schema({"slug": _S, "intent": _enum(INTENTS), "depth": _enum(DEPTHS), "level": _enum(TIERS),
                              "knowledge": _enum(KNOWLEDGE),
                              "clear": {"anyOf": [_enum(SETTING_KEYS), {"type": "array", "items": _enum(SETTING_KEYS)}]},
                              "keep_studying": _enum(("on", "off"))}, ["slug"])),
    "ken_print": (b_print, "Printouts (ken print): scaffold a reference sheet or a session printout prefilled from "
                           "the record (subject: a second sitting the same day), or render print/*.md to HTML "
                           "(pdf: also PDF; unchanged pages are skipped unless all).",
                  _schema({"slug": _S, "scaffold": _enum(("sheet", "session")), "subject": _S, "pdf": _B,
                           "all": _B}, ["slug"])),
    "ken_regrade": (b_regrade, "Correct the grade of an answer already recorded (ken regrade): a correction row; "
                               "the answer's log row is never rewritten. why is required.",
                    _schema({"slug": _S, "concept": _S, "result": _enum(RESULTS), "why": _S, "by": _enum(BY),
                             "on": _S, "n": _count(1, 100), "piece": _S}, ["slug", "concept", "result", "why"])),
    "ken_explore_new": (b_explore_new, "Record a curiosity conversation (ken explore new): a paper picked apart, a "
                                       "problem broken down, or open back-and-forth. Never graded: places nothing, "
                                       "makes nothing due. hole: a hole found in a claim (the tutor's own included); "
                                       "adjusted: the claim after them. Writes curiosity.jsonl.",
                        _xs({"title": _S, "kind": _enum(EXPLORE_KINDS), "source": _LIST, "explored": _S,
                                 "question": _LIST, "hole": _LIST, "adjusted": _S, "file": _S, "stuck": _S},
                                ["title"])),
    "ken_explore_stuck": (b_explore_stuck, "The what-stuck line of a curiosity entry, in the learner's words "
                                           "(ken explore stuck). Never scored. Writes curiosity.jsonl.",
                          _xs({"id": _count(1, 10**6), "text": _S}, ["id", "text"])),
    "ken_explore_bridge": (b_explore_bridge, "Bridge a curiosity entry to a studied concept (ken explore bridge). "
                                             "mapping is the gate: one sentence of what the two share underneath; "
                                             "without it there is no bridge. distance: near (same field) or far. "
                                             "Refused on a pair's control concept. Writes curiosity.jsonl.",
                           _xs({"id": _count(1, 10**6),
                                    "concept": {**_S, "description": "topic/concept, e.g. ml-basics/learning-rate"},
                                    "mapping": _S,
                                    "distance": _enum(DISTANCES), "by": _enum(BY)},
                                   ["id", "concept", "mapping", "distance"])),
    "ken_explore_used": (b_explore_used, "Score a bridge after offering it (ken explore used): unused, landed (the "
                                         "learner's answer used the mapping) or extended. The bridge is scored, "
                                         "never the learner. Writes curiosity.jsonl.",
                         _xs({"bid": _count(1, 10**6), "outcome": _enum(OUTCOMES), "where": _enum(WHERE),
                                  "note": _S}, ["bid", "outcome"])),
    "ken_explore_list": (b_explore_list, "Every curiosity entry with its what-stuck line and bridges, the bridge "
                                         "score by distance, and the pairs of the n = 1 experiment (ken explore "
                                         "list). Read only.", _xs({"json": _B})),
    "ken_explore_pairs": (b_explore_pairs, "The n = 1 experiment's outcomes (ken explore pairs): per pair, cold "
                                           "recall at 7 and 30 days and a transfer item, bridged vs control, with "
                                           "the smallest effect the pairs could detect. Read only.",
                          _xs({"json": _B})),
    "ken_explore_bridges": (b_explore_bridges, "The live bridges, for the tutor's pass over a topic before teaching "
                                               "(ken explore bridges): use one after the core explanation, as a "
                                               "question. all: faded ones too. Read only.",
                            _xs({"slug": _S, "all": _B, "json": _B})),
}


# --- running ken -------------------------------------------------------------------------

def _clip(b, whole=False):
    """Output past MAX_OUTPUT is cut, with a line that says so. A JSON document (``whole``) is never
    cut: half a document does not parse, so it is replaced by the line alone."""
    s = b.decode("utf-8", "replace")
    if len(s) > MAX_OUTPUT:
        if whole:
            return (f"[the JSON document is {len(s)} characters, over the {MAX_OUTPUT} this server returns; "
                    "a cut document does not parse, so none is returned: ask for one topic or role, or raise "
                    "KENLOOP_MCP_MAX_OUTPUT]")
        s = s[:MAX_OUTPUT] + f"\n[output cut at {MAX_OUTPUT} characters; ask for one topic or role]"
    return s


def _answer(text, error=False):
    return {"content": [{"type": "text", "text": text}], "isError": error}


WRITE_VERBS = {"explore", "record", "taught", "note", "close", "gap", "regrade", "focus", "settings", "foundations", "print"}


def ken_exe():
    """The `ken` installed beside this server first (same venv: a client may start ken-mcp by its full
    path with that venv not on PATH), then PATH."""
    here = Path(sys.executable).parent
    for name in ("ken", "ken.exe"):
        p = here / name
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return shutil.which("ken")


def run_ken(argv):
    exe = ken_exe()
    if not exe:
        return _answer("NOT EVALUABLE: no `ken` beside this server or on PATH (pip install kenloop).", True)
    try:
        home = study_home()
        cp = _run_group([exe, "--home", str(home), *argv], cwd=home if home.is_dir() else None)
    except subprocess.TimeoutExpired:
        maybe = (" It writes: the change may have been made before it was stopped; read it back "
                 "before retrying, or a ledger row is doubled.") if argv and argv[0] in WRITE_VERBS else ""
        return _answer(f"NOT EVALUABLE: ken did not answer within {TIMEOUT:g} s.{maybe}", True)
    except (OSError, ValueError) as e:
        return _answer(f"NOT EVALUABLE: could not run ken: {getattr(e, 'strerror', None) or type(e).__name__}.",
                       True)
    raw_err = cp.stderr.decode("utf-8", "replace")
    out, err, rc = _clip(cp.stdout, whole="--json" in argv), _clip(cp.stderr), cp.returncode
    # ken's own crash line, or a Python traceback, at the START of a line of the whole stream: an
    # echoed value can never start a line (values hold no line breaks)
    crashed = bool(CRASH.search(raw_err))
    if rc in LABELS and not crashed:
        # 64 did nothing: the call named an unknown topic or concept, or was malformed. isError
        # says so to a model that reads the flag before the text
        label, error = LABELS[rc], rc == 64
    elif crashed:
        label, error = "ken crashed (internal error); this is not an answer", True
    elif rc < 0:
        label, error = f"ken was killed by signal {-rc}; this is not an answer", True
    else:
        label, error = "unexpected exit code; this is not an answer", True
    if "--json" in argv and out.startswith("[the JSON document is"):
        error = True                        # no document came back: a reader must not take the label as an answer
    parts = [f"exit {rc}: {label}"]
    if out.strip():
        parts.append(out.rstrip())
    if err.strip():
        parts.append("stderr:\n" + err.rstrip())
    return _answer("\n".join(parts), error)


def _run_group(argv, cwd=None):
    p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         shell=False, cwd=cwd, start_new_session=os.name == "posix")
    try:
        out, err = p.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL) if hasattr(os, "killpg") else p.kill()
        except OSError:
            pass
        p.communicate()
        raise
    return subprocess.CompletedProcess(argv, p.returncode, out, err)


def call_tool(name, args):
    spec = TOOLS.get(name)
    if spec is None:
        raise KeyError(name)
    args = {} if args is None else args
    if not isinstance(args, dict):
        return _answer("refused: arguments must be an object", True)
    unknown = sorted(set(args) - set(spec[2]["properties"]))
    if unknown:
        return _answer(f"refused: unknown argument(s): {', '.join(k[:40] for k in unknown)}", True)
    try:
        argv = spec[0](args)
    except Refused as e:
        return _answer(f"refused: {e}", True)
    return run_ken(argv)


# --- JSON-RPC over stdio -----------------------------------------------------------------

def handle(msg):
    if not isinstance(msg, dict):
        return _err(None, -32600, "invalid request")
    if "id" not in msg:
        return None
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params")
    if not isinstance(method, str) or mid is None or isinstance(mid, (dict, list, bool)) or (
            isinstance(mid, float) and not math.isfinite(mid)):
        return _err(None, -32600, "invalid request")
    if method == "initialize":
        want = params.get("protocolVersion") if isinstance(params, dict) else None
        return _ok(mid, {"protocolVersion": want if want in SUPPORTED else SUPPORTED[0],
                         "capabilities": {"tools": {}}, "serverInfo": {"name": "kenloop", "version": _version()}})
    if method == "ping":
        return _ok(mid, {})
    if method == "tools/list":
        return _ok(mid, {"tools": [{"name": n, "description": s[1], "inputSchema": s[2]} for n, s in TOOLS.items()]})
    if method == "tools/call":
        if not isinstance(params, dict) or not isinstance(params.get("name"), str):
            return _err(mid, -32602, "tools/call needs a tool name")
        try:
            return _ok(mid, call_tool(params["name"], params.get("arguments")))
        except KeyError:
            return _err(mid, -32602, f"unknown tool: {params['name'][:60]}")
    return _err(mid, -32601, f"method not found: {method[:60]}")


def _version():
    """The installed version; '+source' when ken runs from a source checkout (an editable install),
    whose code may be ahead of that number (0.1.2 was served from main)."""
    try:
        from importlib.metadata import distribution
        dist = distribution("kenloop")
        direct = json.loads(dist.read_text("direct_url.json") or "{}")
        if (direct.get("dir_info") or {}).get("editable"):
            # an editable install's metadata keeps the version it was installed at; the source is the truth
            from . import __version__
            return f"{__version__}+source"
        return dist.version
    except Exception:        # noqa: BLE001 - a version is informational; never fail the handshake on it
        return "unknown"


def _ok(mid, result):
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _err(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def _send(out, obj):
    out.write((json.dumps(obj, separators=(",", ":")) + "\n").encode("utf-8"))
    out.flush()


def serve(inp, out):
    while True:
        line = inp.readline(MAX_MESSAGE + 1)
        if not line:
            return
        if len(line) > MAX_MESSAGE and not line.endswith(b"\n"):
            while True:
                rest = inp.readline(65536)
                if not rest or rest.endswith(b"\n"):
                    break
            _send(out, _err(None, -32600, "message larger than 1 MiB refused"))
            continue
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except (ValueError, RecursionError):
            _send(out, _err(None, -32700, "parse error"))
            continue
        try:
            resp = handle(msg)
        except Exception:        # noqa: BLE001 - one bad call must never end the session
            mid = msg.get("id") if isinstance(msg, dict) else None
            mid = None if isinstance(mid, (dict, list, bool)) else mid
            resp = _err(mid, -32603, "internal error") if isinstance(msg, dict) and "id" in msg else None
        if resp is not None:
            _send(out, resp)


def main() -> int:
    serve(sys.stdin.buffer, sys.stdout.buffer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
