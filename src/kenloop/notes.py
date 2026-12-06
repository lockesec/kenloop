"""Notes: every note a topic has collected, in one place to read and go over.

A tutor leaves notes in several folders of a topic - the reference sheet and session printouts
(print/), a from-the-ground-up note per concept (foundations/), notes on course material
(reading/), graded dialogues (dialogues/) and ladder rungs (ladder/) - and the learner had to dig
for them. `ken notes` lists them; `--html` builds one page to bookmark.

    ken notes                  # every topic: how many notes of each kind, the newest few
    ken notes SLUG             # one topic: every note by kind, newest first, title and date
    ken notes --html           # <home>/notes/index.html: every note rendered, linked from one page

The HTML is rebuilt by `ken close` after every lesson, so the page is current without a step of its
own. Pages are rendered by the printout module's reader (self-contained, HTML in a note is shown as
text, nothing fetched). Nothing here is evidence: no credit or schedule reads it.
"""
from __future__ import annotations

import datetime as _dt
import html
import re
from pathlib import Path

from . import printout as P
from .core import home as H
from .core import learn as L
from .core.errors import OK

KINDS = (                     # (folder, label) in reading order
    ("print", "Reference sheet and session printouts"),
    ("foundations", "Foundations: one note per concept"),
    ("reading", "Reading notes"),
    ("dialogues", "Dialogues"),
    ("ladder", "Ladder rungs"),
)
SITE = "notes"
_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def _title(p: Path) -> str:
    try:
        for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if ln.strip():
                t = re.sub(r"^#+\s*", "", ln).strip()
                return (t if len(t) <= 140 else t[:140].rsplit(" ", 1)[0] + " \u2026") or p.stem
    except OSError:
        pass
    return p.stem


def _date(p: Path) -> str:
    m = _DATE.search(p.name)
    if m:
        return m.group(1)
    try:
        return _dt.date.fromtimestamp(p.stat().st_mtime).isoformat()
    except OSError:
        return ""


def collect(cfg, slug) -> list:
    """[(kind, label, [(date, title, path)] newest first)] for one topic; hidden folders are skipped
    (dialogues/.graded holds the grader's copies)."""
    base = L.tdir(cfg, slug)
    out = []
    for kind, label in KINDS:
        d = base / kind
        if not d.is_dir():
            continue
        files = [p for p in d.rglob("*.md") if not any(part.startswith(".") for part in p.relative_to(d).parts)]
        rows = sorted(((_date(p), _title(p), p) for p in files), key=lambda r: (r[0], r[2].name), reverse=True)
        if rows:
            out.append((kind, label, rows))
    return out


def show(cfg, slug=None) -> int:
    slugs = [slug] if slug else L.topics(cfg)
    if slug:
        L.need_topic(cfg, slug)
    total = 0
    for s in slugs:
        groups = collect(cfg, s)
        n = sum(len(r) for _k, _l, r in groups)
        total += n
        if not n:
            if slug:
                print(f"{s}: no notes yet (a tutor writes them under print/, foundations/, reading/ ...)")
            continue
        print(f"{s}: {n} note(s)")
        for _kind, label, rows in groups:
            print(f"  {label} ({len(rows)})")
            for date, title, p in (rows if slug else rows[:3]):
                print(f"    {date}  {title}  ({p.relative_to(cfg.home).as_posix()})")
            if not slug and len(rows) > 3:
                print(f"    ... {len(rows) - 3} more: `{H.PROG} notes {s}`")
    if not slug:
        print(f"{total} note(s) in {len(slugs)} topic(s); one page to read them all: `{H.PROG} notes --html`")
    return OK


_BACK = '<p style="font-size:9pt"><a href="{up}index.html">&larr; all notes</a></p>\n'


def build(cfg, quiet=False) -> Path:
    """Render every note to <home>/notes/<topic>/<kind>/<name>.html and write notes/index.html."""
    site = cfg.home / SITE
    parts = [f"# Notes\n\nEvery note the tutor has written, by topic, newest first. Rebuilt {H.today().isoformat()} "
             f"(`{H.PROG} notes --html`; `{H.PROG} close` rebuilds it after each lesson).\n"]
    count = 0
    for s in L.topics(cfg):
        groups = collect(cfg, s)
        if not groups:
            continue
        try:
            title = L.load_config(cfg, s).get("title", s)
        except Exception:   # noqa: BLE001 - a damaged topic.json still lists its notes, under its slug
            title = s
        parts.append(f"\n## {title} ({s})\n")
        for kind, label, rows in groups:
            parts.append(f"\n### {label}\n")
            for date, ttl, p in rows:
                rel = p.relative_to(L.tdir(cfg, s) / kind).with_suffix(".html")
                out = site / s / kind / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                up = "../" * (len(out.relative_to(site).parts) - 1)
                body = P.page(H.read_text(p, "note"))
                H.write_text(out, body.replace("<body>\n", "<body>\n" + _BACK.format(up=up), 1))
                link = out.relative_to(site).as_posix()
                parts.append(f"- {date} [{ttl.replace(']', ')').replace('[', '(')}]({link})\n")
                count += 1
    site.mkdir(parents=True, exist_ok=True)
    index = site / "index.html"
    H.write_text(index, P.page("".join(parts)))
    if not quiet:
        print(f"{count} note(s) rendered; open {index.resolve().as_uri()}")
    return index


def commands(groups) -> None:
    a = groups[""].add_parser("notes", help="every note a topic has collected (printouts, foundations, reading, "
                                            "dialogues); --html builds one page to read them all")
    a.add_argument("slug", nargs="?")
    a.add_argument("--html", action="store_true", help=f"write <home>/{SITE}/index.html with every note rendered")

    def run(cfg, ns):
        if ns.html:
            build(cfg)
            return OK
        return show(cfg, ns.slug)
    a.set_defaults(run=run)


def rebuild_quietly(cfg) -> str:
    """For `ken close`: refresh the page, never failing the close; '' or a one-line reason."""
    try:
        build(cfg, quiet=True)
        return ""
    except Exception as e:   # noqa: BLE001 - the lesson is recorded; a page that did not rebuild is named
        return f"notes page NOT rebuilt ({type(e).__name__}: {html.escape(str(e))[:80]}); `{H.PROG} notes --html`"
