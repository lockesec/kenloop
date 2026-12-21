"""The syllabus grammar: the concept lines under `## Concepts`, the rungs and their markers under
`## Path`, the question bank, and the closed sets a line may name. Pure text in, data out: no file is
read here, and nothing here imports learn (learn re-exports every name, so `L.parse_syllabus` and the
rest still work)."""
from __future__ import annotations

import re

from .errors import UsageError
from .names import slugify

# What humanity knows about a concept, separate from what you know (syllabus `:: status:`).
# Unmarked is its own state: no mark is not a claim that the matter is settled.
STATUSES = {
    "settled": "textbook and tested: you should be able to defend it",
    "frontier": "active research: the evidence is partial, and saying so earns credit",
    "open": "nobody knows yet: reasoning about the candidate answers earns credit; "
            "calling it solved is a 0 on limits",
}

# How you want to study a topic, or one syllabus line of it (`:: intent:` / `:: depth:`). A line's
# setting overrides its topic's. intent: understand it, or learn what the exam needs to pass.
# depth: where teaching starts and how far it goes (what it is / how it works / why it works).
INTENTS = ("understand", "pass")
DEPTHS = ("exam", "mechanism", "first-principles")    # ordered: shallow to deep
# Where a topic (or one line) sits on its field's ladder, and what kind of knowing it is.
# level: a cert takes its vendor's public tier; a topic of your own covers the field
# ("landscape"), above every tier. A link between two levels is containment, higher over lower; two
# lines at one level are peers. knowledge: concept (what and why), practical (doing it: composing a
# query, not naming the GUI), or mixed. Two axes, so a practical topic is not "between" two tiers.
TIERS = ("beginner", "intermediate", "advanced", "landscape")       # ordered: narrow slice to whole field
KNOWLEDGE = ("concept", "practical", "mixed")
CHOICES = {"intent": INTENTS, "depth": DEPTHS, "level": TIERS, "knowledge": KNOWLEDGE}

EDGES = {"part-of": "part_of", "before": "before"}   # syllabus marker -> concept field


# --- grammars -----------------------------------------------------------------

def name_slug(name: str) -> str:
    """Injective enough for skill names: "c++", "c#" and "c" stay distinct."""
    n = name.replace("++", " plus plus ").replace("+", " plus ").replace("#", " sharp ").replace(".", " dot ")
    return slugify(n)


def concept_id(domain: str, name: str) -> str:
    n = name_slug(name)
    if not n:
        raise UsageError(f"concept name {name!r} has no letters or digits to make an id from")
    if domain and not slugify(domain):
        raise UsageError(f"domain {domain!r} has no letters or digits to make an id from")
    return f"{slugify(domain)}:{n}" if domain else n


def parse_syllabus(text: str) -> list:
    """Concept lines under the "## Concepts" heading. An unknown scope refuses
    the whole parse rather than guessing."""
    out, inside = [], False
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            inside = line[3:].strip().lower() == "concepts"
            continue
        if not inside or not line.lstrip().startswith("-") or "::" not in line:
            continue
        parts = [p.strip() for p in line.lstrip()[1:].split("::")]
        c = {"domain": parts[0], "name": parts[1] if len(parts) > 1 else "", "desc": "",
             "cluster": "", "scope": "exam", "status": "", "part_of": "", "before": "",
             "intent": "", "depth": "", "rung": "", "same": "", "level": "", "knowledge": ""}
        desc = []
        for p in parts[2:]:
            key, _, val = p.partition(":")
            if key in EDGES and val and " " not in val.strip():
                c[EDGES[key]] = val.strip().lower()     # a concept id: this line is a piece of it, or comes before it
            elif key in CHOICES and val:
                v = val.strip().lower()
                if v not in CHOICES[key]:
                    raise UsageError(f"syllabus line {n}: unknown {key} {val!r} ({', '.join(CHOICES[key])})")
                c[key] = v
            elif key == "same" and val and " " not in val.strip():
                c["same"] = slugify(val)           # a key shared with the same idea in other topics (a mapping, no credit moves)
            elif key == "rung" and val and " " not in val.strip():
                c["rung"] = slugify(val)           # the Path rung this line sits on, when not its domain's
            elif key in ("cluster", "scope", "status") and val and " " not in key:
                val = val.strip().lower() if key == "scope" else val
                if key == "scope" and val not in ("exam", "depth"):
                    raise UsageError(f"syllabus line {n}: unknown scope {val!r} (exam or depth)")
                if key == "status" and val.strip().lower() not in STATUSES:
                    raise UsageError(f"syllabus line {n}: unknown status {val!r} ({', '.join(STATUSES)})")
                c[key] = slugify(val) if key == "cluster" else val.strip().lower() if key == "status" else val
            else:
                desc.append(p)
        c["desc"] = " :: ".join(desc)
        if not c["name"] or c["name"] == "(concept)":
            continue
        c["cid"] = concept_id(c["domain"], c["name"])
        if any(o["cid"] == c["cid"] for o in out):
            raise UsageError(f"syllabus line {n}: {c['name']!r} gives concept id {c['cid']!r}, "
                             "which an earlier line already has; rename one")
        out.append(c)
    return out


def parse_questions(text: str) -> dict:
    """{concept id: [question]}. Each question: q, a, why, ref, type,
    d = [(option, misconception)], provenance."""
    bank: dict = {}
    cid, q = None, None
    fields = {"A": "a", "Why": "why", "Ref": "ref", "Type": "type", "Provenance": "provenance"}
    for line in text.splitlines():
        if line.startswith("## "):
            cid, q = line[3:].strip(), None
            bank.setdefault(cid, [])
            continue
        if cid is None:
            continue
        if line.startswith("### Q:"):
            q = {"q": line[6:].strip(), "a": "", "why": "", "ref": "", "type": "", "d": [],
                 "provenance": ""}
            bank[cid].append(q)
            continue
        m = re.match(r"^\s*-\s+\*\*(\w+):\*\*\s*(.*)$", line)
        if q is None or not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if key == "D":
            opt, _, why = val.partition("::")
            q["d"].append((opt.strip(), why.strip()))
        elif key in fields:
            q[fields[key]] = val
    return bank


# --- the `## Path` grammar and the settings rule (line > rung > topic) ----------------------

RUNG = re.compile(r"^\s*\d+\.\s+\*\*([^*]+)\*\*")


def parse_path(text: str) -> list:
    """The rungs, in order: the bold domain of each numbered line under `## Path`."""
    out, inside = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower() == "path"
            continue
        m = RUNG.match(line) if inside else None
        if m:
            d = slugify(m.group(1))
            if d in out:
                raise UsageError(f"## Path lists the rung {d!r} twice")
            out.append(d)
    return out


_MARK = re.compile(r"::\s*(" + "|".join(CHOICES) + r"):\s*([\w-]+)")


_WEIGHT = re.compile(r"::\s*weight:\s*(\S+)")


def path_weights(text: str) -> dict:
    """{rung: share} from `:: weight:N` markers on `## Path` lines: how much of the real exam each rung
    carries, in whole numbers on any scale (percent reads best). {} when no rung names one."""
    out, inside = {}, False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower() == "path"
            continue
        m = RUNG.match(line) if inside else None
        w = _WEIGHT.search(line) if m else None
        if not w:
            continue
        if not re.fullmatch(r"[0-9]{1,4}", w.group(1)):
            raise UsageError(f"## Path rung {m.group(1)!r}: weight {w.group(1)!r} is not a whole number (`:: weight:20`)")
        out[slugify(m.group(1))] = int(w.group(1))
    return out


def path_settings(text: str) -> dict:
    """{domain: {intent/depth: value}} from markers on `## Path` lines (`:: intent:pass`): a whole rung
    set at once, so ingested concept lines need no marker of their own."""
    out, inside = {}, False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower() == "path"
            continue
        m = RUNG.match(line) if inside else None
        if not m:
            continue
        for key, val in _MARK.findall(line):
            v = val.lower()
            if v not in CHOICES[key]:
                raise UsageError(f"## Path rung {m.group(1)!r}: unknown {key} {val!r} ({', '.join(CHOICES[key])})")
            out.setdefault(slugify(m.group(1)), {})[key] = v
    return out
