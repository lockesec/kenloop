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
    code = cli.main(["--home", str(h), *argv])
    out = capsys.readouterr() if capsys else None
    return code, out


def rows(h, topic):
    p = Path(h) / "topics" / topic / "log.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
