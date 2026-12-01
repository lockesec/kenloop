"""A stdio MCP server that exposes a fixed set of `ken` verbs to an assistant.

stdlib only. It runs the installed `ken` command with an argv list (shell=False), never
imports the package's internals, and never chooses the study home: `ken` resolves it as it
always does ($KENLOOP_HOME, then the XDG data dir), from the environment the server was
started with. The contract, short form (the same as crossbox's server):

  * a fixed verb allowlist; no free-form command, flag or path;
  * every value is validated first; a value that starts with "-" is refused;
  * the one path argument (a resume for check-claims) must be relative, with no ".." part,
    and must RESOLVE inside the home (symlinks followed); ken runs from the home, so a file
    in the launching directory can never be read in its place;
  * text values refuse control and line-separator characters (U+2028 and kin would forge
    lines in the tutor log, which ken reads with splitlines);
  * ken's own exit codes are answers: 0 ok, 1 findings or refused, 2 NOT EVALUABLE,
    3 drift, 64 usage; anything else, a death by signal or a traceback is a tool error
    that carries the output; a timeout or a missing `ken` is NOT EVALUABLE;
  * output is clipped, so a long board cannot flood the context;
  * no exception ends the server: a bad call answers -32603 and it keeps serving.

Register it with Claude Code (user scope, once):  claude mcp add kenloop -- ken-mcp
Why it exists: tutors and coding sessions drove `ken` through a shell, where a value
starting with "--" or holding quotes broke the call, and a full board flooded the context.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import unicodedata
from pathlib import Path

SUPPORTED = ("2025-11-25", "2025-06-18", "2025-03-26")
MAX_MESSAGE = 1 << 20
MAX_OUTPUT = int(os.environ.get("KENLOOP_MCP_MAX_OUTPUT", str(24 * 1024)))
MAX_TEXT = 2000
TIMEOUT = float(os.environ.get("KENLOOP_MCP_TIMEOUT", "60"))

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
CONCEPT = re.compile(r"^[a-z0-9][a-z0-9._-]{0,99}(?::[a-z0-9][a-z0-9._-]{0,199})?$")
ROLE = re.compile(r"^[a-z0-9][a-z0-9-]{0,199}$")
RESULTS = ("ok", "partial", "miss")
MODES = ("practice", "exam", "diagnose", "learn", "dialogue", "teach", "predict")
CONFIDENCE = ("low", "med", "high")
QTYPES = ("recall", "applied", "edge", "comparison", "debugging")
ETYPES = ("term-confusion", "concept-conflation", "wrong-scope", "detail-slip", "misapplication", "other")
DEPTHS = ("exam", "mechanism", "first-principles")
LABELS = {0: "ok", 1: "findings or refused (an answer, not a tool failure)",
          2: "NOT EVALUABLE: ken could not look; this is not a pass",
          3: "DRIFT: the record disagrees with its log", 64: "usage error (an answer: the call was malformed)"}


def study_home() -> Path:
    """The home ken itself would use ($KENLOOP_HOME, then XDG, then the default): the server passes
    it to ken explicitly and runs ken from it, so the two can never disagree about where it is."""
    from .core.home import resolve_home
    return resolve_home()[0]


CRASH = re.compile(r"^(?:ken: internal error, result NOT EVALUABLE:|Traceback \(most recent call last\):$)", re.M)


class Refused(Exception):
    """An argument the server will not pass on."""


def _str(a, name, required=True):
    v = a.get(name)
    if v is None:
        if required:
            raise Refused(f"missing argument: {name}")
        return None
    if not isinstance(v, str):
        raise Refused(f"{name} must be a string")
    try:
        v.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(f"{name} holds text that is not valid Unicode (a lone surrogate)") from None
    return v


def _ident(a, name, rx, what, required=True):
    v = _str(a, name, required)
    if v is None:
        return None
    if not rx.fullmatch(v):
        raise Refused(f"{name} {v[:60]!r} is not a valid {what}")
    return v


def _choice(a, name, allowed, required=False):
    v = _str(a, name, required)
    if v is not None and v not in allowed:
        raise Refused(f"{name} must be one of {', '.join(allowed)}")
    return v


def _text(a, name, required=True):
    v = _str(a, name, required)
    if v is None:
        return None
    if not v.strip():
        raise Refused(f"{name} is empty")
    if v.lstrip().startswith("-"):
        raise Refused(f"{name} starts with '-'")
    if any(unicodedata.category(c) in ("Cc", "Zl", "Zp") for c in v):
        raise Refused(f"{name} contains a control or line-separator character")
    if len(v) > MAX_TEXT:
        raise Refused(f"{name} is longer than {MAX_TEXT} characters")
    return v


def _bool(a, name):
    v = a.get(name)
    if v is None:
        return False
    if not isinstance(v, bool):
        raise Refused(f"{name} must be true or false")
    return v


def _relpath(a, name):
    v = _str(a, name)
    if not v or v.startswith(("/", "~", "-")) or "\\" in v or "\x00" in v:
        raise Refused(f"{name} must be a relative path inside the study home")
    if any(part in ("", "..") for part in v.split("/")):
        raise Refused(f"{name} may not hold an empty or '..' part")
    home = study_home().resolve()
    try:
        (home / v).resolve().relative_to(home)
    except ValueError:
        raise Refused(f"{name} resolves outside the study home (a symlink?)") from None
    return str(home / v)


# --- the verbs ---------------------------------------------------------------------------

def b_next(a):
    t = _ident(a, "topic", SLUG, "topic slug", required=False)
    return ["next"] + (["--topic", t] if t else []) + (["--candidates"] if _bool(a, "candidates") else [])


def b_session(a):
    return ["session", _ident(a, "slug", SLUG, "topic slug")] + (["--brief"] if _bool(a, "brief") else [])


def b_board(a):
    return ["board"]


def b_due(a):
    return ["due"]


def b_mastery(a):
    return ["mastery", _ident(a, "slug", SLUG, "topic slug")]


def b_talk(a):
    return ["talk", _ident(a, "slug", SLUG, "topic slug"), _ident(a, "concept", CONCEPT, "concept id")]


def b_cert_exam(a):
    argv = ["cert", "exam", _ident(a, "slug", SLUG, "topic slug")]
    n = a.get("n")
    if n is not None:
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 200:
            raise Refused("n must be an integer from 1 to 200")
        argv += ["--n", str(n)]
    return argv


def b_notes(a):
    t = _ident(a, "slug", SLUG, "topic slug", required=False)
    return ["notes"] + ([t] if t else [])


def b_doctor(a):
    return ["doctor"]


def b_jobs_board(a):
    return ["jobs", "board"]


def b_jobs_show(a):
    return ["jobs", "show", _ident(a, "slug", ROLE, "role slug")]


def b_jobs_check_claims(a):
    return ["jobs", "check-claims", _relpath(a, "resume")] + (["--acronyms"] if _bool(a, "acronyms") else [])


def b_record(a):
    argv = ["record", _ident(a, "slug", SLUG, "topic slug"), _ident(a, "concept", CONCEPT, "concept id"),
            _choice(a, "result", RESULTS, required=True)]
    for name, allowed in (("mode", MODES), ("confidence", CONFIDENCE), ("qtype", QTYPES), ("etype", ETYPES)):
        v = _choice(a, name, allowed)
        if v:
            argv += [f"--{name}", v]
    note = _text(a, "note", required=False)
    if note:
        argv += ["--note", note]
    if _bool(a, "guess"):
        argv.append("--guess")
    return argv


def b_taught(a):
    argv = ["taught", _ident(a, "slug", SLUG, "topic slug"), _ident(a, "concept", CONCEPT, "concept id")]
    note = _text(a, "note", required=False)
    depth = _choice(a, "depth", DEPTHS)
    return argv + (["--note", note] if note else []) + (["--depth", depth] if depth else [])


def b_note(a):
    text = _text(a, "text")
    if _bool(a, "learner"):
        if a.get("slug") is not None:
            raise Refused("a learner note names no topic: pass slug or learner, not both")
        return ["note", "--learner", text]
    return ["note", _ident(a, "slug", SLUG, "topic slug"), text]


def _schema(props, required=()):
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


_S, _B = {"type": "string"}, {"type": "boolean"}


def _enum(values):
    return {"type": "string", "enum": list(values)}


TOOLS = {
    "ken_next": (b_next, "The single most useful thing to do now (ken next); with topic, what to do next inside "
                         "that topic's session. Read only.",
                 _schema({"topic": _S, "candidates": _B})),
    "ken_session": (b_session, "Start a study session: settings, where the learner is, tutor notes, the mode line "
                               "and what to do next in one topic (ken session). Read only.",
                    _schema({"slug": _S, "brief": _B}, ["slug"])),
    "ken_board": (b_board, "Every topic: mastery and what is due (ken board). Read only.", _schema({})),
    "ken_due": (b_due, "Reviews due today (ken due). Read only.", _schema({})),
    "ken_mastery": (b_mastery, "Badges per concept of one topic, with calibration and exam coverage (ken mastery). "
                               "Read only.", _schema({"slug": _S}, ["slug"])),
    "ken_talk": (b_talk, "What is known about one concept and how the learner's reasoning on it has gone "
                         "(ken talk). Read only.", _schema({"slug": _S, "concept": _S}, ["slug", "concept"])),
    "ken_cert_exam": (b_cert_exam, "Draw a practice exam from a topic's question bank, across domains by size "
                                   "(ken cert exam). Read only: record each graded answer with ken_record.",
                      _schema({"slug": _S, "n": {"type": "integer", "minimum": 1, "maximum": 200}}, ["slug"])),
    "ken_notes": (b_notes, "Every note the tutor has written - printouts, foundations, reading notes, "
                           "dialogues - by topic and kind, newest first, with paths (ken notes). Read only; "
                           "the learner reads them all from <home>/notes/index.html.",
                  _schema({"slug": _S})),
    "ken_doctor": (b_doctor, "Health of the study home and its sidecars (ken doctor; no --fix). Read only.",
                   _schema({})),
    "ken_jobs_board": (b_jobs_board, "Every tracked role in one table (ken jobs board). Read only.", _schema({})),
    "ken_jobs_show": (b_jobs_show, "One role's record (ken jobs show). Read only.", _schema({"slug": _S}, ["slug"])),
    "ken_jobs_check_claims": (b_jobs_check_claims, "Every term a resume states must be held in facts.md "
                                                   "(ken jobs check-claims). resume is a path relative to the "
                                                   "study home. Read only.",
                              _schema({"resume": _S, "acronyms": _B}, ["resume"])),
    "ken_record": (b_record, "Record one graded attempt on a concept (ken record). Writes the learner's log.",
                   _schema({"slug": _S, "concept": _S, "result": _enum(RESULTS), "mode": _enum(MODES),
                            "confidence": _enum(CONFIDENCE), "qtype": _enum(QTYPES), "etype": _enum(ETYPES),
                            "note": _S, "guess": _B}, ["slug", "concept", "result"])),
    "ken_taught": (b_taught, "Record that a concept was taught today: no credit, first cold recall tomorrow "
                             "(ken taught). Writes the learner's log.",
                   _schema({"slug": _S, "concept": _S, "note": _S, "depth": _enum(DEPTHS)}, ["slug", "concept"])),
    "ken_note": (b_note, "A dated tutor note on how the learner learns, per topic or (learner) across topics "
                         "(ken note). Prose, never evidence. Writes tutor.md or learner.md.",
                 _schema({"slug": _S, "text": _S, "learner": _B}, ["text"])),
}


# --- running ken -------------------------------------------------------------------------

def _clip(b):
    s = b.decode("utf-8", "replace")
    if len(s) > MAX_OUTPUT:
        s = s[:MAX_OUTPUT] + f"\n[output cut at {MAX_OUTPUT} characters; ask for one topic or role]"
    return s


def _answer(text, error=False):
    return {"content": [{"type": "text", "text": text}], "isError": error}


def run_ken(argv):
    exe = shutil.which("ken")
    if not exe:
        return _answer("NOT EVALUABLE: the `ken` command is not on PATH (pip install kenloop).")
    try:
        home = study_home()
        cp = _run_group([exe, "--home", str(home), *argv], cwd=home if home.is_dir() else None)
    except subprocess.TimeoutExpired:
        return _answer(f"NOT EVALUABLE: ken did not answer within {TIMEOUT:g} s.")
    except (OSError, ValueError) as e:
        return _answer(f"NOT EVALUABLE: could not run ken: {getattr(e, 'strerror', None) or type(e).__name__}.")
    raw_err = cp.stderr.decode("utf-8", "replace")
    out, err, rc = _clip(cp.stdout), _clip(cp.stderr), cp.returncode
    # ken's own crash line, or a Python traceback, at the START of a line of the whole stream: an
    # echoed value can never start a line (values hold no line breaks) - F4 of the 11-30 review
    crashed = bool(CRASH.search(raw_err))
    if rc in LABELS and not crashed:
        label, error = LABELS[rc], False
    elif crashed:
        label, error = "ken crashed (internal error); this is not an answer", True
    elif rc < 0:
        label, error = f"ken was killed by signal {-rc}; this is not an answer", True
    else:
        label, error = "unexpected exit code; this is not an answer", True
    parts = [f"exit {rc}: {label}"]
    if out.strip():
        parts.append(out.rstrip())
    if err.strip():
        parts.append("stderr:\n" + err.rstrip())
    return _answer("\n".join(parts), error)


def _run_group(argv, cwd=None):
    p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         shell=False, cwd=cwd, start_new_session=os.name == "posix")
    try:
        out, err = p.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL) if hasattr(os, "killpg") else p.kill()
        except OSError:
            pass
        p.communicate()
        raise
    return subprocess.CompletedProcess(argv, p.returncode, out, err)


def call_tool(name, args):
    spec = TOOLS.get(name)
    if spec is None:
        raise KeyError(name)
    args = {} if args is None else args
    if not isinstance(args, dict):
        return _answer("refused: arguments must be an object", True)
    unknown = sorted(set(args) - set(spec[2]["properties"]))
    if unknown:
        return _answer(f"refused: unknown argument(s): {', '.join(k[:40] for k in unknown)}", True)
    try:
        argv = spec[0](args)
    except Refused as e:
        return _answer(f"refused: {e}", True)
    return run_ken(argv)


# --- JSON-RPC over stdio -----------------------------------------------------------------

def handle(msg):
    if not isinstance(msg, dict):
        return _err(None, -32600, "invalid request")
    if "id" not in msg:
        return None
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params")
    if not isinstance(method, str) or isinstance(mid, (dict, list, bool)) or (
            isinstance(mid, float) and not math.isfinite(mid)):
        return _err(None, -32600, "invalid request")
    if method == "initialize":
        want = params.get("protocolVersion") if isinstance(params, dict) else None
        return _ok(mid, {"protocolVersion": want if want in SUPPORTED else SUPPORTED[0],
                         "capabilities": {"tools": {}}, "serverInfo": {"name": "kenloop", "version": _version()}})
    if method == "ping":
        return _ok(mid, {})
    if method == "tools/list":
        return _ok(mid, {"tools": [{"name": n, "description": s[1], "inputSchema": s[2]} for n, s in TOOLS.items()]})
    if method == "tools/call":
        if not isinstance(params, dict) or not isinstance(params.get("name"), str):
            return _err(mid, -32602, "tools/call needs a tool name")
        try:
            return _ok(mid, call_tool(params["name"], params.get("arguments")))
        except KeyError:
            return _err(mid, -32602, f"unknown tool: {params['name'][:60]}")
    return _err(mid, -32601, f"method not found: {method[:60]}")


def _version():
    try:
        from importlib.metadata import version
        return version("kenloop")
    except Exception:        # noqa: BLE001 - a version is informational; never fail the handshake on it
        return "unknown"


def _ok(mid, result):
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _err(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def _send(out, obj):
    out.write((json.dumps(obj, separators=(",", ":")) + "\n").encode("utf-8"))
    out.flush()


def serve(inp, out):
    while True:
        line = inp.readline(MAX_MESSAGE + 1)
        if not line:
            return
        if len(line) > MAX_MESSAGE and not line.endswith(b"\n"):
            while True:
                rest = inp.readline(65536)
                if not rest or rest.endswith(b"\n"):
                    break
            _send(out, _err(None, -32600, "message larger than 1 MiB refused"))
            continue
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except (ValueError, RecursionError):
            _send(out, _err(None, -32700, "parse error"))
            continue
        try:
            resp = handle(msg)
        except Exception:        # noqa: BLE001 - one bad call must never end the session
            mid = msg.get("id") if isinstance(msg, dict) else None
            mid = None if isinstance(mid, (dict, list, bool)) else mid
            resp = _err(mid, -32603, "internal error") if isinstance(msg, dict) and "id" in msg else None
        if resp is not None:
            _send(out, resp)


def main() -> int:
    serve(sys.stdin.buffer, sys.stdout.buffer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
