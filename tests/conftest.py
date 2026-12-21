import json
import shutil
from pathlib import Path

import pytest

from kenloop import cli
from kenloop.career import config as CC

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "demo"

WEB = """name = "web"
[categories]
protocols = ["http", "https", "http/2", "tls", "dns", "websockets"]
api = ["rest", "json", "graphql", "openapi"]
security = ["oauth", "cors", "csrf", "rate limiting"]
ops = ["caching", "cdn", "load balancing", "observability", "docker"]
data = ["sql", "postgresql"]
"""


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-20")
    monkeypatch.delenv("KENLOOP_HOME", raising=False)
    from kenloop.career import ats
    ats._WARNED.clear()                       # warn-once is per command; each test starts fresh
    from kenloop.core import ledger
    ledger._NEWER_SAID.clear()


@pytest.fixture
def home(tmp_path):
    """A minimal initialised HOME with the web pack and an empty facts sheet."""
    h = tmp_path / "home"
    assert cli.main(["--home", str(h), "init"]) == 0
    (h / "lexicons" / "web.toml").write_text(WEB)
    (h / "config.toml").write_text('[ats]\npacks = ["web"]\n')
    (h / "facts.md").write_text("## Held\n")
    return h


@pytest.fixture
def cfg(home):
    return CC.load(home)


@pytest.fixture
def demo(tmp_path):
    h = tmp_path / "demo"
    shutil.copytree(DEMO, h)
    return h


def run(h, *argv, capsys=None):
    """Run one command; with capsys, the output is this command's alone (earlier output is dropped)."""
    if capsys:
        capsys.readouterr()
    code = cli.main(["--home", str(h), *argv])
    out = capsys.readouterr() if capsys else None
    return code, out


def doctor(h, capsys):
    """`ken doctor --json` on a home: (exit code, the report)."""
    code, out = run(h, "doctor", "--json", capsys=capsys)
    return code, json.loads(out.out)


def session(h, capsys, slug, *extra):
    """`ken session SLUG --json`: (exit code, the view)."""
    code, out = run(h, "session", slug, *extra, "--json", capsys=capsys)
    return code, json.loads(out.out)


def lens(h, capsys, slug):
    """`ken lens SLUG --json`: (exit code, the view)."""
    code, out = run(h, "lens", slug, "--json", capsys=capsys)
    return code, json.loads(out.out)


def links_view(h, capsys, *extra):
    """`ken links [extra] --json`: (exit code, the view)."""
    code, out = run(h, "links", *extra, "--json", capsys=capsys)
    return code, json.loads(out.out)


def lens_row(d, concept) -> dict:
    """The lens line of one concept, found by a piece of its id."""
    return next(r for r in d["lines"] if concept in r["concept"])


def kinds(d) -> set:
    return {i["kind"] for i in d["items"]}


def item(d, kind) -> dict:
    found = [i for i in d["items"] if i["kind"] == kind]
    assert len(found) == 1, (kind, d["items"])
    return found[0]


def rows(h, topic):
    p = Path(h) / "topics" / topic / "log.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def basic_topic(home, concepts=("a", "b")):
    """Topic `t` with one concept `d:<c>` per name, planned and synced."""
    assert run(home, "plan", "t")[0] == 0
    p = home / "topics" / "t" / "syllabus.md"
    text = p.read_text().rstrip() + "\n"
    for c in concepts:
        text += f"- d :: {c} :: about {c}\n"
    p.write_text(text)
    assert run(home, "sync", "t")[0] == 0


def make_topic(cfg, home, slug, lines, level="", outlets=()):
    """Topic `slug` whose syllabus is exactly `lines` (one concept line each), synced; `level` sets the start."""
    from kenloop.core import learn as L
    L.plan(cfg, slug, outlets=outlets) if outlets else L.plan(cfg, slug)
    (home / "topics" / slug / "syllabus.md").write_text("## Concepts\n" + "".join(f"- {x}\n" for x in lines))
    L.sync(cfg, slug, quiet=True)
    if level:
        run(home, "settings", slug, "--level", level)


def at(monkeypatch, day):
    """Move today to `day` for the rest of the test."""
    monkeypatch.setenv("KENLOOP_TODAY", day)


def doc_section(bullet: str) -> str:
    """The text of one `--json` bullet in docs/commands.md (``- `<bullet>`:`` up to the next bullet or
    blank line): a field named anywhere else in the doc does not count as documented for this view."""
    doc = (Path(__file__).resolve().parents[1] / "docs" / "commands.md").read_text()
    assert doc.count(f"- `{bullet}`") == 1, f"no single bullet for {bullet!r}"
    rest = doc.split(f"- `{bullet}`", 1)[1]
    return min(rest.split("\n- `", 1)[0], rest.split("\n\n", 1)[0], key=len)
