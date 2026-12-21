"""CLI <-> MCP parity, read from ken's own parser. The MCP tools mirror CLI verbs by
hand; this test makes every CLI option of a mirrored verb a decision: exposed by the tool (with the
same choices), or excluded here with the reason. A new CLI flag fails until someone decides."""
import argparse

import pytest

from kenloop import cli
from kenloop import mcp_server as M

# CLI dest -> MCP property, where the names differ on purpose (every topic argument is `slug`)
RENAMED = {"topic": "slug", "every": "all"}

# CLI options a tool leaves out, each with why
EXCLUDED = {
    "ken_next": {"all": "every rule's evaluation: a debugging view", "json": "for scripts; the tool returns text"},
    "ken_notes": {"html": "the tool returns the listing; the learner opens notes/index.html"},
    "ken_doctor": {"fix": "ken_doctor is read only by design"},
    "ken_jobs_board": {"min_fit": "a filter; the whole table fits", "status": "a filter; the whole table fits"},
    "ken_record": {k: "dialogue rows: mode dialogue is not offered over MCP (graded by a rubric)"
                   for k in ("after", "after_confidence", "before", "broke", "claude_wrong", "grader", "held",
                             "next_step", "open", "rubric")},
    "ken_settings": {"check": "goes with --migrate", "migrate": "a one-time maintenance rename, not a lesson step"},
}

# what a tutor must be able to say about an answer, or credit is wrong
CREDIT = {"ken_record": {"hint_depth", "lookup", "piece", "guess", "confidence", "depth"}}

# choices a tool narrows on purpose
NARROWED = {("ken_record", "mode"): {"dialogue", "teach"}}


def _sub(parser, name):
    for a in parser._actions:
        if isinstance(a, argparse._SubParsersAction) and name in a.choices:
            return a.choices[name]
    return None


def cli_parser_for(tool):
    words = tool[len("ken_"):].split("_")
    p = _sub(cli.build_parser(), words[0])
    if p is not None and words[0] in ("jobs", "cert", "explore") and len(words) > 1:
        p = _sub(p, "-".join(words[1:]))
    return p


def _choices(schema):
    if "enum" in schema:
        return set(schema["enum"])
    for alt in schema.get("anyOf", ()):
        got = alt.get("enum") or alt.get("items", {}).get("enum")
        if got:
            return set(got)
    return None


@pytest.mark.parametrize("tool", sorted(M.TOOLS))
def test_every_cli_option_of_a_mirrored_verb_is_exposed_or_excluded_with_a_reason(tool):
    p = cli_parser_for(tool)
    assert p is not None, f"{tool}: no CLI verb found to mirror"
    props = set(M.TOOLS[tool][2]["properties"])
    missing = []
    for a in p._actions:
        if a.dest == "help" or isinstance(a, argparse._SubParsersAction):
            continue
        name = RENAMED.get(a.dest, a.dest)
        if name not in props and a.dest not in EXCLUDED.get(tool, {}):
            missing.append(a.dest)
    assert not missing, f"{tool} does not expose CLI option(s) {missing}: expose them or exclude with a reason"


@pytest.mark.parametrize("tool", sorted(M.TOOLS))
def test_an_excluded_option_still_exists_in_the_cli(tool):
    dests = {a.dest for a in cli_parser_for(tool)._actions}
    stale = set(EXCLUDED.get(tool, {})) - dests
    assert not stale, f"{tool}: exclusions for options the CLI no longer has: {sorted(stale)}"


@pytest.mark.parametrize("tool", sorted(M.TOOLS))
def test_every_enum_matches_the_cli_choices(tool):
    p = cli_parser_for(tool)
    by_name = {RENAMED.get(a.dest, a.dest): a for a in p._actions}
    for name, schema in M.TOOLS[tool][2]["properties"].items():
        mine, a = _choices(schema), by_name.get(name)
        if mine is None or a is None or not a.choices:
            continue
        theirs = {c for c in a.choices if c != ""} - NARROWED.get((tool, name), set())
        assert mine == theirs, f"{tool}.{name}: MCP {sorted(mine)} vs CLI {sorted(theirs)}"


def test_the_credit_flags_are_exposed():
    for tool, need in CREDIT.items():
        assert need <= set(M.TOOLS[tool][2]["properties"]), f"{tool} lacks {need - set(M.TOOLS[tool][2]['properties'])}"


def test_no_advertised_record_mode_always_fails(monkeypatch):
    """Every mode in the schema builds an argv ken accepts (dialogue was advertised and always refused)."""
    for mode in M.TOOLS["ken_record"][2]["properties"]["mode"]["enum"]:
        argv = M.b_record({"slug": "t", "concept": "a:b", "result": "ok", "mode": mode})
        ns = cli.build_parser().parse_args(argv)
        assert ns.mode == mode
