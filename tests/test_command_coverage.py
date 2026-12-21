"""Every top-level command is in the command list, and every command the documents name exists.

The list is the code block under `## Commands` in docs/commands.md. A command counts as listed
when a line of that block names it as `ken <verb>`, or as `| <verb>` after another command on the
same line (`ken mastery SLUG | misconceptions SLUG`). The other direction reads README, DESIGN,
SECURITY, CHANGELOG, docs/ and skills/: a backticked `ken <word>`, or a line that starts with
`ken <word>`, must name a real command.
"""
import argparse
import re
from pathlib import Path

from kenloop.cli import build_parser

ROOT = Path(__file__).resolve().parents[1]

# Commands deliberately left out of the list, each with the reason. Empty today.
UNLISTED: dict = {}


def _verbs() -> set:
    sub = [a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    assert len(sub) == 1, "expected one set of top-level commands"
    return set(sub[0].choices)


def _command_block() -> str:
    text = (ROOT / "docs" / "commands.md").read_text(encoding="utf-8")
    section = text.split("\n## Commands\n", 1)[1]
    return section.split("```", 2)[1]


def _listed(block: str) -> set:
    return set(re.findall(r"(?:\bken|\s\|) ([a-z][a-z-]*)\b", block))


def _documents() -> list:
    files = [ROOT / n for n in ("README.md", "DESIGN.md", "SECURITY.md", "CHANGELOG.md")]
    files += sorted((ROOT / "docs").glob("*.md")) + sorted((ROOT / "skills").rglob("*.md"))
    return [f for f in files if f.exists()]


def test_every_command_is_in_the_command_list():
    missing = _verbs() - _listed(_command_block()) - set(UNLISTED)
    assert not missing, f"commands missing from docs/commands.md ## Commands: {sorted(missing)}"


def test_the_allowlist_names_only_real_unlisted_commands():
    verbs, listed = _verbs(), _listed(_command_block())
    stale = {v for v in UNLISTED if v not in verbs or v in listed}
    assert not stale, f"UNLISTED entries that are not commands or are now listed: {sorted(stale)}"


def test_every_command_the_documents_name_exists():
    verbs, wrong = _verbs(), []
    for f in _documents():
        text = f.read_text(encoding="utf-8")
        for m in re.finditer(r"`ken ([a-z][a-z-]*)|^\s*(?:\$ )?ken ([a-z][a-z-]*)", text, re.M):
            word = m.group(1) or m.group(2)
            if word not in verbs:
                line = text.count("\n", 0, m.start()) + 1
                wrong.append(f"{f.relative_to(ROOT)}:{line}: ken {word}")
    assert not wrong, "documents name commands that do not exist:\n" + "\n".join(wrong)


def test_the_checks_can_fail():
    """Negative controls: a missing line and a made-up command are both caught."""
    block = _command_block()
    assert "notes" not in _listed("ken print SLUG\nken xnotes [SLUG]\n")
    assert "notes" in _listed(block)
    assert "nosuchverb" not in _verbs()
    assert _listed("ken mastery SLUG | misconceptions SLUG") == {"mastery", "misconceptions"}
