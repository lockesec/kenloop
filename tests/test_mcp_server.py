"""The ken MCP server: a fixed verb allowlist, values validated before any call, ken's exit codes
read as answers, and a real round trip against a study home through the installed command."""
import io
import json
import os
import sys
from pathlib import Path

import pytest

from kenloop import mcp_server as M
from kenloop.core import learn as L


def call(name, **args):
    return M.call_tool(name, args)


def text(r):
    return r["content"][0]["text"]


def test_the_handshake_and_the_tool_list():
    r = M.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})
    assert r["result"]["protocolVersion"] == "2025-06-18" and r["result"]["serverInfo"]["name"] == "kenloop"
    names = {t["name"] for t in M.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]}
    assert {"ken_session", "ken_next", "ken_record", "ken_cert_exam", "ken_jobs_check_claims", "ken_notes"} <= names
    assert M.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert M.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "rm"}})["error"]["code"] == -32602


def test_the_server_enums_are_kens_own():
    """Parity: the allowlists the server validates against are the package's, so they cannot drift apart.
    Two modes are left out on purpose: a dialogue is graded by a rubric ken_record does not take, and a
    taught row goes through ken_taught."""
    assert M.MODES == tuple(m for m in L.MODES if m not in ("dialogue", "teach"))
    assert M.CONFIDENCE == L.CONFIDENCE and M.QTYPES == L.QTYPES and "pbq" in L.QTYPES
    assert M.ETYPES == L.ETYPES and M.DEPTHS == L.DEPTHS


@pytest.mark.parametrize("name,args,why", [
    ("ken_session", {"slug": "--home=/etc"}, "not a valid topic slug"),
    ("ken_session", {"slug": "ai-901", "rm": True}, "unknown argument"),
    ("ken_record", {"slug": "t", "concept": "a:b", "result": "great"}, "result must be one of"),
    ("ken_record", {"slug": "t", "concept": "a:b", "result": "ok", "note": "--force"}, "starts with '-'"),
    ("ken_record", {"slug": "t", "concept": "a:b", "result": "ok", "note": "two\nlines"}, "line-separator"),
    ("ken_jobs_check_claims", {"resume": "../../etc/passwd"}, "'..' part"),
    ("ken_jobs_check_claims", {"resume": "/etc/passwd"}, "relative path"),
    ("ken_cert_exam", {"slug": "t", "n": 9999}, "n must be"),
    ("ken_note", {"slug": "t", "text": "x", "learner": True}, "not both"),
])
def test_bad_values_are_refused_before_ken_runs(monkeypatch, name, args, why):
    monkeypatch.setattr(M, "run_ken", lambda argv: pytest.fail(f"ken ran with {argv}"))
    r = M.call_tool(name, args)
    assert r["isError"] and why in text(r)


def test_a_missing_ken_is_not_evaluable_never_a_pass(monkeypatch, tmp_path):
    monkeypatch.setattr(M.shutil, "which", lambda _n: None)
    monkeypatch.setattr(M.sys, "executable", str(tmp_path / "python"))
    r = call("ken_board")
    # an error to a model that reads the flag first (it was isError false)
    assert r["isError"] and text(r).startswith("NOT EVALUABLE")


def test_ken_beside_the_server_is_found_with_nothing_on_path(monkeypatch, tmp_path):
    """A client starts ken-mcp by its full path, its venv not on PATH."""
    ken = tmp_path / "ken"
    ken.write_text("#!/bin/sh\n")
    ken.chmod(0o755)
    monkeypatch.setattr(M.sys, "executable", str(tmp_path / "python"))
    monkeypatch.setattr(M.shutil, "which", lambda _n: None)
    assert M.ken_exe() == str(ken)


@pytest.fixture
def live(home, monkeypatch):
    """The installed command on PATH (this interpreter's bin) and KENLOOP_HOME at the test home."""
    monkeypatch.setenv("KENLOOP_HOME", str(home))
    monkeypatch.setenv("PATH", str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", ""))
    if not M.ken_exe():
        # CI sets KENLOOP_REQUIRE_MCP_LIVE after installing the package, so the live round trips can
        # never skip there unnoticed (they skipped on every CI run)
        if os.environ.get("KENLOOP_REQUIRE_MCP_LIVE"):
            pytest.fail("KENLOOP_REQUIRE_MCP_LIVE is set but no ken is installed beside this interpreter")
        pytest.skip("the ken command is not installed beside this interpreter")
    return home


def test_a_real_round_trip_records_through_ken_and_reads_back(live):
    assert L.plan  # the package is importable; the server itself only shells out
    from kenloop import cli
    assert cli.main(["--home", str(live), "plan", "t"]) == 0
    (live / "topics" / "t" / "syllabus.md").write_text("# T\n\n## Concepts\n- d :: Alpha :: the first idea\n")
    assert cli.main(["--home", str(live), "sync", "t"]) == 0
    r = call("ken_taught", slug="t", concept="d:alpha", note="worked example")
    assert not r["isError"] and text(r).startswith("exit 0"), text(r)
    s = call("ken_session", slug="t", brief=True)
    assert "taught today: d:alpha" in text(s)
    bad = call("ken_record", slug="t", concept="d:nope", result="ok")
    assert bad["isError"] and text(bad).startswith("exit 64")             # nothing was recorded (row 67d)


def test_stdio_serves_and_survives_garbage():
    inp = io.BytesIO(b'not json\n{"jsonrpc":"2.0","id":7,"method":"ping"}\n')
    out = io.BytesIO()
    M.serve(inp, out)
    lines = [json.loads(x) for x in out.getvalue().splitlines()]
    assert lines[0]["error"]["code"] == -32700 and lines[1] == {"jsonrpc": "2.0", "id": 7, "result": {}}


# --- the 2026-11-30 adversarial review: each finding pinned by its own repro ----------------------

def test_f1_a_resume_is_read_from_the_home_never_from_the_launching_directory(live, tmp_path, monkeypatch):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "outside.md").write_text("I used Terraform and Docker.\n")
    monkeypatch.chdir(elsewhere)
    r = call("ken_jobs_check_claims", resume="outside.md")
    assert "docker" not in text(r).lower() and "not found" in text(r)


def test_f2_a_symlink_out_of_the_home_is_refused(live, tmp_path, monkeypatch):
    out = tmp_path / "out.md"
    out.write_text("Kubernetes\n")
    (live / "resumes").mkdir(exist_ok=True)
    (live / "resumes" / "link.md").symlink_to(out)
    monkeypatch.setattr(M, "run_ken", lambda argv: pytest.fail(f"ken ran with {argv}"))
    r = call("ken_jobs_check_claims", resume="resumes/link.md")
    assert r["isError"] and "outside the study home" in text(r)


@pytest.mark.parametrize("sep", [" ", " ", "\x0b", "\x1d", "\x85"])
def test_f3_line_separators_cannot_forge_tutor_log_lines(monkeypatch, sep):
    monkeypatch.setattr(M, "run_ken", lambda argv: pytest.fail(f"ken ran with {argv}"))
    r = call("ken_note", slug="t", text=f"ok{sep}## 1999-01-01{sep}- forged")
    assert r["isError"] and "line-separator" in text(r)


def test_f4_an_echoed_value_never_reads_as_a_crash(live):
    for v in ("internal error", "Traceback (most recent call last)"):
        r = call("ken_jobs_check_claims", resume=v)
        assert not r["isError"] and text(r).startswith("exit 2: NOT EVALUABLE"), text(r)


def test_f4_a_real_crash_line_is_a_tool_error(monkeypatch):
    class CP:
        returncode, stdout = 2, b""
        stderr = b"ken: internal error, result NOT EVALUABLE: ValueError: boom\n"
    monkeypatch.setattr(M, "_run_group", lambda argv, cwd=None: CP)
    monkeypatch.setattr(M.shutil, "which", lambda _n: "/bin/ken")
    assert call("ken_board")["isError"]


def test_f5_a_non_finite_id_is_an_invalid_request():
    r = M.handle({"jsonrpc": "2.0", "id": float("nan"), "method": "ping"})
    assert r["error"]["code"] == -32600 and r["id"] is None


# --- the surface a tutor needs to finish a lesson over MCP -----------------------

def argv_of(monkeypatch, name, **args):
    seen = []
    monkeypatch.setattr(M, "run_ken", lambda argv: seen.append(argv) or M._answer("exit 0: ok"))
    r = M.call_tool(name, args)
    assert not r["isError"], text(r)
    return seen[0]


@pytest.mark.parametrize("name,args,argv", [
    ("ken_due", {}, ["due"]),
    ("ken_due", {"slug": "ai-901"}, ["due", "ai-901"]),
    ("ken_due", {"lane": "career", "limit": 5}, ["due", "--lane", "career", "--limit", "5"]),
    ("ken_next", {"slug": "ai-901"}, ["next", "--topic", "ai-901"]),
    ("ken_next", {"topic": "ai-901"}, ["next", "--topic", "ai-901"]),
    ("ken_close", {"slug": "t", "three": ["a", "b"], "fuzzy": "f", "perceived": "a solid 4",
                   "ideas": ["d:alpha"], "why": 2, "acts": 0},
     ["close", "t", "--three", "a", "--three", "b", "--fuzzy", "f", "--perceived", "a solid 4",
      "--idea", "d:alpha", "--acts", "0", "--why", "2"]),
    ("ken_gap", {"slug": "t", "concept": "-", "text": "skipped a step", "kind": "step"},
     ["gap", "t", "-", "skipped a step", "--kind", "step"]),
    ("ken_gaps", {"slug": "t", "review": True}, ["gaps", "t", "--review"]),
    ("ken_focus", {}, ["focus"]),
    ("ken_focus", {"target": "career", "why": "interviews"}, ["focus", "career", "--why", "interviews"]),
    ("ken_foundations", {"slug": "t", "concept": "d:alpha", "scaffold": True}, ["foundations", "t", "d:alpha", "--scaffold"]),
    ("ken_settings", {"slug": "t", "intent": "pass", "keep_studying": "on"},
     ["settings", "t", "--intent", "pass", "--keep-studying", "on"]),
    ("ken_print", {"slug": "t", "scaffold": "session", "subject": "genai"},
     ["print", "t", "--scaffold", "session", "--subject", "genai"]),
    ("ken_print", {"slug": "t", "pdf": True}, ["print", "t", "--pdf"]),
    # what a tutor could not say over MCP
    ("ken_record", {"slug": "t", "concept": "d:a", "result": "ok", "hint_depth": 2},
     ["record", "t", "d:a", "ok", "--hint-depth", "2"]),
    ("ken_record", {"slug": "t", "concept": "d:a", "result": "ok", "lookup": True}, ["record", "t", "d:a", "ok", "--lookup"]),
    ("ken_record", {"slug": "t", "concept": "d:a", "result": "partial", "piece": "the mask", "depth": "exam"},
     ["record", "t", "d:a", "partial", "--piece", "the mask", "--depth", "exam"]),
    ("ken_taught", {"slug": "t", "concept": "d:a", "overview": True}, ["taught", "t", "d:a", "--overview"]),
    # the guess-first step of ken-climb: what was guessed travels with the prediction
    ("ken_record", {"slug": "t", "concept": "d:a", "result": "miss", "mode": "predict", "before": "it halves"},
     ["record", "t", "d:a", "miss", "--mode", "predict", "--before", "it halves"]),
    ("ken_talk", {"slug": "t", "protocol": True}, ["talk", "t", "--protocol"]),
    ("ken_talk", {"slug": "t", "concept": "d:a"}, ["talk", "t", "d:a"]),
    ("ken_next", {"lane": "interest"}, ["next", "interest"]),
    ("ken_settings", {"slug": "t", "clear": ["depth", "level"]}, ["settings", "t", "--clear", "depth", "--clear", "level"]),
    ("ken_settings", {"slug": "t", "clear": "depth", "intent": "pass"},
     ["settings", "t", "--intent", "pass", "--clear", "depth"]),
    ("ken_regrade", {"slug": "t", "concept": "d:alpha", "result": "ok", "why": "only the rule was asked",
                     "by": "learner", "on": "2030-03-19"},
     ["regrade", "t", "d:alpha", "ok", "--why", "only the rule was asked", "--by", "learner", "--on", "2030-03-19"]),
])
def test_each_new_tool_builds_kens_own_argv(monkeypatch, name, args, argv):
    assert argv_of(monkeypatch, name, **args) == argv


@pytest.mark.parametrize("name,args,why", [
    ("ken_next", {"slug": "a", "topic": "b"}, "pass one"),
    ("ken_due", {"slug": "a", "lane": "career"}, "not both"),
    ("ken_close", {"slug": "t", "three": ["a", "b", "c", "d"]}, "at most 3"),
    ("ken_close", {"slug": "t", "three": ["--fuzzy"]}, "starts with '-'"),
    ("ken_close", {"slug": "t", "why": "why does it scale?"}, "must be an integer"),
    ("ken_close", {"slug": "t", "ideas": ["../x"]}, "not a valid concept id"),
    ("ken_gap", {"slug": "t", "concept": "--x", "text": "t"}, "not a valid concept id"),
    ("ken_focus", {"target": "--home"}, "must be a topic slug"),
    ("ken_focus", {"why": "x"}, "goes with a target"),
    ("ken_foundations", {"slug": "t", "scaffold": True}, "pass concept"),
    ("ken_print", {"slug": "t", "subject": "Gen AI"}, "not a valid subject"),
    ("ken_regrade", {"slug": "t", "concept": "d:a", "result": "ok"}, "missing argument: why"),
    ("ken_regrade", {"slug": "t", "concept": "d:a", "result": "ok", "why": "w", "on": "yesterday"}, "not a valid date"),
    ("ken_settings", {"slug": "t", "intent": "pass", "clear": "intent"}, "pass one"),
    ("ken_settings", {"slug": "t", "depth": "exam", "clear": "depth"}, "pass one"),
    ("ken_close", {"slug": "t"}, "nothing in it"),
    ("ken_record", {"slug": "t", "concept": "d:a", "result": "ok", "hint_depth": 7}, "hint_depth must be"),
    ("ken_record", {"slug": "t", "concept": "d:a", "result": "ok", "mode": "dialogue"}, "mode must be one of"),
    ("ken_next", {"slug": "a", "lane": "career"}, "not both"),
    ("ken_settings", {"slug": "t", "clear": ["depth", "colour"]}, "clear must be one of"),
    ("ken_settings", {"slug": "t", "clear": ["level"], "level": "advanced"}, "pass one"),
    ("ken_regrade", {"slug": "t", "concept": "d:a", "result": "ok", "why": "w", "on": "2026-02-30"}, "not a calendar date"),
    ("ken_jobs_check_claims", {"resume": "a\nken: internal error, result NOT EVALUABLE: x"}, "relative path"),
])
def test_new_tools_refuse_bad_values_before_ken_runs(monkeypatch, name, args, why):
    monkeypatch.setattr(M, "run_ken", lambda argv: pytest.fail(f"ken ran with {argv}"))
    r = M.call_tool(name, args)
    assert r["isError"] and why in text(r), text(r)


def test_every_advertised_argument_says_what_it_means():
    """A model fills arguments from the schema alone: a bare `"depth": {"enum": [...]}` or `"before":
    {"type": "string"}` says nothing about what to put there."""
    missing = [f"{name}.{k}" for name, (_b, _d, schema) in M.TOOLS.items()
               for k, v in schema["properties"].items() if not v.get("description")]
    assert not missing, missing


def _doc_rows(text):
    import re
    return dict(re.findall(r"^\| `(ken_[a-z_]+)` \| (.*) \|$", text, re.M))


def test_the_docs_list_every_tool_with_the_description_the_server_gives():
    doc = (Path(__file__).resolve().parents[1] / "docs" / "mcp.md").read_text(encoding="utf-8")
    assert _doc_rows(doc) == {n: d for n, (_b, d, _s) in M.TOOLS.items()}


def test_the_doc_row_check_can_fail():
    assert _doc_rows("| `ken_next` | old words |\n") == {"ken_next": "old words"}
    assert _doc_rows("| `ken_next` | old words |\n") != {n: d for n, (_b, d, _s) in M.TOOLS.items()}


def test_every_topic_argument_is_named_slug():
    """ken_next alone took `topic`, and two first calls were refused on it."""
    for name, (_b, _d, schema) in M.TOOLS.items():
        if name == "ken_focus":
            continue                                                     # a target, not only a topic
        assert "topic" not in schema["properties"] or "slug" in schema["properties"], name


def test_a_tutor_can_finish_a_lesson_over_mcp(live):
    from kenloop import cli
    assert cli.main(["--home", str(live), "plan", "t"]) == 0
    (live / "topics" / "t" / "syllabus.md").write_text("# T\n\n## Concepts\n- d :: Alpha :: the first idea\n")
    assert cli.main(["--home", str(live), "sync", "t"]) == 0
    for name, args in (("ken_taught", {"slug": "t", "concept": "d:alpha"}),
                       ("ken_close", {"slug": "t", "three": ["alpha"], "fuzzy": "beta", "ideas": ["d:alpha"], "why": 1}),
                       ("ken_print", {"slug": "t", "scaffold": "session"}),
                       ("ken_due", {"slug": "t"})):
        r = call(name, **args)
        assert not r["isError"] and text(r).startswith("exit 0"), (name, text(r))
    md = (live / "topics" / "t" / "print" / "session-2030-03-20.md").read_text()
    assert "three: alpha" in md and "first cold recall of Alpha" in md


def test_an_editable_install_reports_the_source_version(monkeypatch):
    from kenloop import __version__

    class Dist:
        version = "0.1.0"

        @staticmethod
        def read_text(name):
            return '{"dir_info": {"editable": true}, "url": "file:///src"}'
    import importlib.metadata as md
    monkeypatch.setattr(md, "distribution", lambda _n: Dist)
    assert M._version() == f"{__version__}+source"
    Dist.read_text = staticmethod(lambda name: None)
    assert M._version() == "0.1.0"


def test_a_timed_out_write_says_it_may_have_written(monkeypatch):
    """Review F2: a retry after a timeout on a ledger write doubles the row."""
    import subprocess

    def slow(argv, cwd=None):
        raise subprocess.TimeoutExpired(argv, 1)
    monkeypatch.setattr(M, "_run_group", slow)
    monkeypatch.setattr(M.shutil, "which", lambda _n: "/bin/ken")
    assert "may have been made" in text(call("ken_close", slug="t", fuzzy="x"))
    assert "may have been made" not in text(call("ken_board"))


def test_a_null_request_id_is_an_invalid_request():
    """{"id": null} was answered as if it were a request id."""
    r = M.handle({"jsonrpc": "2.0", "id": None, "method": "ping"})
    assert r["error"]["code"] == -32600


@pytest.mark.parametrize("raw,want", [("nan", 60.0), ("inf", 60.0), ("-5", 60.0), ("abc", 60.0), ("0", 60.0),
                                      ("120", 120.0), ("", 60.0)])
def test_the_timeout_setting_is_held_to_a_sane_range(monkeypatch, raw, want):
    monkeypatch.setenv("KENLOOP_MCP_TIMEOUT", raw)
    assert M._env_number("KENLOOP_MCP_TIMEOUT", 60.0, 1.0, 3600.0) == want


def test_a_negative_output_cap_cannot_clip_every_answer(monkeypatch):
    monkeypatch.setenv("KENLOOP_MCP_MAX_OUTPUT", "-5")
    assert M._env_number("KENLOOP_MCP_MAX_OUTPUT", 24 * 1024, 1024, 4 << 20, int) == 24 * 1024


def test_the_installed_server_runs_ken_with_nothing_on_path(live, tmp_path):
    """A client starts ken-mcp by its full path; with its venv off PATH it answered
    NOT EVALUABLE for every call. The installed server, PATH empty of it, still reaches ken."""
    import subprocess
    server = Path(sys.executable).parent / "ken-mcp"
    if not server.is_file():
        if os.environ.get("KENLOOP_REQUIRE_MCP_LIVE"):
            pytest.fail("ken-mcp is not installed beside this interpreter")
        pytest.skip("ken-mcp is not installed beside this interpreter")
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "ken_board", "arguments": {}}}]
    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "KENLOOP_HOME": str(live)}
    cp = subprocess.run([str(server)], input="".join(json.dumps(m) + "\n" for m in msgs).encode(),
                        capture_output=True, env=env, timeout=60)
    reply = json.loads(cp.stdout.decode().splitlines()[1])["result"]
    assert "no `ken` beside this server" not in text(reply) and not text(reply).startswith("NOT EVALUABLE: no")




def test_a_json_document_over_the_limit_is_refused_not_cut(monkeypatch):
    """The 24 KiB clip cut a --json document in half: it no longer parsed."""
    monkeypatch.setattr(M, "MAX_OUTPUT", 1024)
    doc = ('{"rows": [' + ",".join(['"x"'] * 600) + "]}").encode()
    assert len(doc) > 1024
    assert M._clip(doc).startswith('{"rows"')                    # text is cut, and says so
    whole = M._clip(doc, whole=True)
    assert whole.startswith("[the JSON document is") and "rows" not in whole


def test_ken_gaps_refuses_review_with_json_before_ken_runs():
    """ken refuses `gaps --review --json` (64); the tool passed the pair through to it."""
    with pytest.raises(M.Refused, match="not both"):
        M.b_gaps({"review": True, "json": True})
    assert M.b_gaps({"json": True}) == ["gaps", "--json"]
