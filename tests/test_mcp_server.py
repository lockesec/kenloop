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
    """Parity: the allowlists the server validates against are the package's, so they cannot drift apart."""
    assert M.MODES == L.MODES and M.CONFIDENCE == L.CONFIDENCE and M.QTYPES == L.QTYPES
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


def test_a_missing_ken_is_not_evaluable_never_a_pass(monkeypatch):
    monkeypatch.setattr(M.shutil, "which", lambda _n: None)
    r = call("ken_board")
    assert not r["isError"] and text(r).startswith("NOT EVALUABLE")


@pytest.fixture
def live(home, monkeypatch):
    """The installed command on PATH (this interpreter's bin) and KENLOOP_HOME at the test home."""
    monkeypatch.setenv("KENLOOP_HOME", str(home))
    monkeypatch.setenv("PATH", str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", ""))
    if not M.shutil.which("ken"):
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
    assert not bad["isError"] and not text(bad).startswith("exit 0")       # ken's refusal is an answer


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
