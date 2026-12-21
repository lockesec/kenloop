"""Damage one row of each declared ledger in turn and run every read view: a view whose answer changes
must say so, by its exit code or in words. Behaviour over the whole surface, so a new reader or a new
ledger is held to the rule without a test of its own."""
import re
import shutil
from pathlib import Path

import pytest

from kenloop import curiosity as C
from kenloop.career import config as CC
from kenloop.core import ledger as LG

from conftest import run

GOLDEN = Path(__file__).parent / "golden" / "v0.2.0"
TOPICS = ("alpha", "beta", "gamma")
HOME_VIEWS = ("session", "session --json", "board", "board --json",
              "next --all", "next --json", "due", "due --json", "ask", "sessions", "held",
              "held --json", "links", "proposals", "gaps", "branch", "focus", "map", "explore list", "explore bridges",
              "explore pairs")
TOPIC_VIEWS = ("due {}", "due {} --warmup", "quiz {}", "mastery {}", "mastery {} --json", "session {}",
               "session {} --json", "talk {}", "calibration {}", "misconceptions {}", "beliefs {}", "branch {}", "map {}",
               "gaps {}", "sessions {}", "place {}", "held {}", "proposals {}", "cert exam {}", "cert assessment {}")
VIEWS = [*HOME_VIEWS, *(v.format(t) for v in TOPIC_VIEWS for t in TOPICS)]
SAID = re.compile(r"NOT EVALUABLE|not evaluable|DAMAGED|damaged|unreadable|cannot be read|"
                  r"validation failure", re.I)        # `next` sends you to `ken validate`, which names the row


@pytest.fixture
def full(tmp_path, monkeypatch):
    """The golden home with a row in every declared ledger."""
    monkeypatch.setenv("KENLOOP_TODAY", "2030-02-01")
    h = tmp_path / "home"
    shutil.copytree(GOLDEN, h)
    cfg = CC.load(h)
    C.new(cfg, "how a router learns")
    C.bridge(cfg, 1, "alpha/net:addresses", "both name a thing by where it is", "far")
    return h


def _ledger_files(h, name, scope):
    return [h / name] if scope == "home" else sorted((h / "topics").glob(f"*/{name}"))


def _views(h, capsys):
    out = {}
    for v in VIEWS:
        code, o = run(h, *v.split(), capsys=capsys)
        out[v] = (code, o.out.replace(str(h), "HOME"), len(SAID.findall(o.out + o.err)))
    return out


_CLEAN: dict = {}


def _undamaged(h, capsys):
    """The views of the untouched home, read once: every test starts from the same rows on the same day."""
    if not _CLEAN:
        _CLEAN.update(_views(h, capsys))
    return _CLEAN


def _silent(before, after):
    return [f"{v}: exit {after[v][0]}" for v in VIEWS
            if after[v][1] != before[v][1] and after[v][0] in (0, 1) and after[v][2] <= before[v][2]]


@pytest.mark.parametrize("ledger", LG.LEDGERS, ids=lambda d: d.file)
def test_no_view_changes_its_answer_in_silence_when_a_ledger_is_damaged(full, capsys, ledger):
    files = [p for p in _ledger_files(full, ledger.file, ledger.scope) if p.is_file() and p.read_text().strip()]
    assert files, f"the golden home holds no {ledger.file}: add a row to it in `full`"
    before = _undamaged(full, capsys)
    assert 64 not in {c for c, _o, _n in before.values()}, [v for v in VIEWS if before[v][0] == 64]
    p = files[0]
    lines = p.read_text().splitlines()
    p.write_text("\n".join([*lines[:-1], lines[-1][:len(lines[-1]) // 2]]) + "\n")
    after = _views(full, capsys)
    assert _silent(before, after) == []


def test_the_sweep_catches_a_reader_that_drops_the_problem(full, capsys, monkeypatch):
    from kenloop.core import branches as B
    before = _undamaged(full, capsys)
    (full / "scouts.jsonl").write_text("{broken\n")
    monkeypatch.setattr(B, "provider_problems", lambda cfg: [])
    assert any(x.startswith("branch alpha") for x in _silent(before, _views(full, capsys)))
