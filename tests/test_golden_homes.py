"""Homes written by released versions of ken, replayed by this one.

Each tests/golden/<version>/ is the data directory that release wrote (tests/golden/make_home.sh runs
its own source over one fixed script touching every ledger; MANIFEST lists each command and its exit
code). A field added, renamed or read differently must still read every released home: no crash, no
row read as damaged, and the documented upgrade path (`ken rebuild` per topic) ends clean without
rewriting a ledger. Add a home at every release: `sh tests/golden/make_home.sh <tag>`.
"""
import re
import shutil
from pathlib import Path

import pytest

from kenloop import cli
from kenloop.core import ledger as LG

GOLDEN = Path(__file__).resolve().parent / "golden"
VERSIONS = sorted((p.name for p in GOLDEN.iterdir() if (p / "MANIFEST").is_file()),
                  key=lambda n: tuple(int(x) for x in re.findall(r"\d+", n)))   # v0.10 after v0.9

# A release whose stored state predates a change in what replay derives reads as DRIFT until
# `ken rebuild` (CHANGELOG, "Upgrading from 0.1.2": last_review joined the stored schedule). A release
# not listed here must replay clean with no rebuild.
NEEDS_REBUILD = {"v0.1.2"}

# Ledgers declared since the newest golden home was written: not in any released home yet. A new
# ledger goes here until the next release's home is added; a listed one that the newest home has fails.
NOT_YET_RELEASED: set = set()

READS = (["validate"], ["doctor"], ["next"], ["next", "--all"], ["board"], ["due"], ["links"], ["sessions"],
         ["jobs", "board"], ["mastery", "alpha"], ["lens", "alpha"], ["session", "alpha"], ["map", "alpha"],
         ["beliefs", "alpha"], ["calibration", "alpha"], ["misconceptions", "alpha"], ["gaps"],
         ["proposals"], ["trail"], ["focus"], ["ask"], ["cert", "exam", "gamma", "--n", "1"])


def _topics(h: Path) -> list:
    return sorted(p.name for p in (h / "topics").iterdir() if (p / "syllabus.md").is_file())


def _ledgers(h: Path) -> dict:
    return {str(p.relative_to(h)): p.read_bytes() for p in sorted(h.rglob("*.jsonl"))}


@pytest.fixture(params=VERSIONS)
def golden(request, tmp_path):
    h = tmp_path / "home"
    shutil.copytree(GOLDEN / request.param, h)
    return request.param, h


def _ken(h, capsys, *argv):
    code = cli.main(["--home", str(h), *argv])
    out = capsys.readouterr()
    return code, out.out + out.err


def test_there_is_a_golden_home_per_release_and_each_wrote_something():
    assert {"v0.1.2", "v0.2.0", "v0.3.0"} <= set(VERSIONS)
    for v in VERSIONS:
        ok = [ln for ln in (GOLDEN / v / "MANIFEST").read_text().splitlines() if ln.startswith("0 ")]
        assert len(ok) >= 30, f"{v}: only {len(ok)} commands succeeded when it was written"


def test_every_read_runs_on_a_released_home_without_a_crash(golden, capsys):
    v, h = golden
    for argv in READS:
        code, text = _ken(h, capsys, *argv)
        assert code in (0, 1, 2, 3), (v, argv, code)
        assert "internal error" not in text and "Traceback" not in text, (v, argv, text[-400:])
    code, text = _ken(h, capsys, "validate")
    assert code == 0, (v, "validate: a released home's rows must all read", text[-600:])


JSON_READS = (["next"], ["doctor"], ["board"], ["due"], ["links"], ["mastery", "alpha"], ["lens", "alpha"],
              ["session", "alpha"], ["gaps"])


def test_every_json_view_reads_a_released_home_as_one_document_that_states_its_code(golden, capsys):
    """A released home's data read as --json: stdout is one document, and its code is the exit code."""
    import json
    v, h = golden
    for argv in JSON_READS:
        code = cli.main(["--home", str(h), *argv, "--json"])
        out = capsys.readouterr()
        d = json.loads(out.out)
        assert d["code"] == code and code in (0, 1, 2, 3), (v, argv, code, out.err[-300:])


def test_a_released_home_replays_clean_or_after_the_documented_rebuild(golden, capsys):
    v, h = golden
    if v not in NEEDS_REBUILD:
        for t in _topics(h):
            assert _ken(h, capsys, "rebuild", t, "--check")[0] == 0, (v, t, "drifts with no rebuild")
    before = _ledgers(h)
    for t in _topics(h):
        assert _ken(h, capsys, "rebuild", t)[0] == 0, (v, t)
    for t in _topics(h):
        code, text = _ken(h, capsys, "rebuild", t, "--check")
        assert code == 0, (v, t, text[-400:])
    assert _ledgers(h) == before, f"{v}: the upgrade rewrote a ledger; only derived state may change"
    for argv in (["doctor"], ["board"], ["due"], ["lens", "alpha"]):
        code, text = _ken(h, capsys, *argv)
        assert code in (0, 1), (v, argv, text[-400:])


def test_the_newest_golden_home_holds_every_declared_ledger():
    newest = GOLDEN / VERSIONS[-1]
    have = {p.name for p in newest.rglob("*.jsonl")}
    declared = {d.file for d in LG.LEDGERS}
    missing = declared - have - NOT_YET_RELEASED
    assert not missing, (f"{VERSIONS[-1]} has no {sorted(missing)}: add the verb that writes it to "
                         "tests/golden/make_home.sh, or list it in NOT_YET_RELEASED until the next release")
    stale = NOT_YET_RELEASED & have
    assert not stale, f"released now, take off NOT_YET_RELEASED: {sorted(stale)}"
