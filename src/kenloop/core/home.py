"""Where your data lives, and the settings that shape the loop.

All state lives in ONE directory you own, never inside the package:

    --home DIR  >  $KENLOOP_HOME  >  $XDG_DATA_HOME/kenloop  >  ~/.local/share/kenloop

The layout (every file and ledger) is documented once, in docs/commands.md "Your data";
tests/test_ledgers.py checks that it names every ledger declared in core/ledger.py.

``KENLOOP_TODAY=YYYY-MM-DD`` fixes the date (tests and the demo use it).
"""
from __future__ import annotations

import contextlib
import datetime as _dt
import json
import math
import os
import re
import sys
import tempfile
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .errors import NotEvaluable, UsageError
from .names import SAFE_NAME, safe_name  # noqa: F401  (H.safe_name, H.SAFE_NAME)

NAME = "kenloop"   # the product: package, data directory, version, user agent, prose
PROG = "ken"       # the command, in every suggested command line

_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def iso_date(s) -> _dt.date:
    """A date written exactly YYYY-MM-DD. `date.fromisoformat` alone also takes 20300401 and
    2030-W14-1; a typed date is held to the one form the docs show."""
    if not isinstance(s, str):
        raise TypeError(f"a date is text, not {type(s).__name__}")
    if not _ISO_DATE.fullmatch(s):
        raise ValueError(f"{s!r} is not YYYY-MM-DD")
    return _dt.date.fromisoformat(s)


def today() -> _dt.date:
    v = os.environ.get("KENLOOP_TODAY", "").strip()
    if v:
        try:
            return iso_date(v)
        except ValueError as e:
            raise UsageError(f"KENLOOP_TODAY={v!r} is not YYYY-MM-DD") from e
    return _dt.date.today()


def parse_day_arg(s, flag: str) -> _dt.date:
    """A date the user typed after `flag`, refused as a usage error unless it is YYYY-MM-DD. Whether a
    future day is allowed is each caller's rule (an exam date must be ahead, a pass behind)."""
    try:
        return iso_date(s)
    except ValueError as e:
        raise UsageError(f"{flag} {s!r} is not YYYY-MM-DD") from e


def resolve_home(flag: str | None = None) -> tuple[Path, str]:
    if flag:
        return Path(flag).expanduser(), "--home"
    env = os.environ.get("KENLOOP_HOME", "").strip()
    if env:
        return Path(env).expanduser(), "$KENLOOP_HOME"
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    if xdg:
        return Path(xdg).expanduser() / NAME, "$XDG_DATA_HOME"
    return Path.home() / ".local" / "share" / NAME, "default"


@dataclass
class Config:
    home: Path
    raw: dict = field(default_factory=dict)   # config.toml, parsed; sidecars read their sections

    @property
    def topics(self) -> Path:
        return self.home / "topics"


def cl(*args) -> list:
    """A suggested command line as argv: the command, then its arguments."""
    return [PROG, *args]


def home_path(home: Path, s) -> Path:
    """A path named in the config or a role's metadata: '~' expanded, absolute as is, else under the
    home. (A path the user TYPES is career.jobs.user_path: the current directory comes first.)"""
    p = Path(s).expanduser()
    return p if p.is_absolute() else home / p


def load_config(home: Path, how: str = "") -> Config:
    """The config of an initialised home: the path and the parsed config.toml. A missing home
    is NOT EVALUABLE, naming the path and how it was resolved; so is a file that does not parse.
    Each sidecar reads and checks its own sections (kenloop.career.config)."""
    if not home.is_dir():
        raise NotEvaluable(f"no {NAME} home at {home} (resolved from {how or 'the given path'}); "
                           f"run `{PROG} init`")
    p = home / "config.toml"
    if not p.exists():
        return Config(home=home)
    try:
        raw = tomllib.loads(p.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, OSError, UnicodeDecodeError) as e:
        raise NotEvaluable(f"{p} does not parse: {e}") from e
    return Config(home=home, raw=raw)


LOCK_WAIT = 60.0      # seconds a command waits for another one in the same home (KENLOOP_LOCK_WAIT)


@contextlib.contextmanager
def locked(home: Path):
    """One command at a time per study home: an exclusive advisory lock on the home directory itself
    (no lock file to commit or leave behind), held for the whole command. The CLI and ken-mcp (which
    runs the CLI) both read the log, decide, append and write concepts.json; two at once could each
    write a state missing the other's row. Waits up to KENLOOP_LOCK_WAIT seconds, then refuses.
    Where the platform has no flock (Windows), commands are not serialised."""
    try:
        import fcntl
    except ImportError:
        yield
        return
    import time
    try:
        wait = float(os.environ.get("KENLOOP_LOCK_WAIT", LOCK_WAIT))
    except ValueError:
        raise UsageError("KENLOOP_LOCK_WAIT must be a number of seconds") from None
    fd = os.open(home, os.O_RDONLY)
    try:
        end = time.monotonic() + max(0.0, wait)
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= end:
                    raise NotEvaluable(f"another {PROG} command is still running in {home} (waited {wait:g}s); "
                                       "nothing was done: run this again when it finishes") from None
                time.sleep(0.05)
        yield
    finally:
        os.close(fd)                  # closing the descriptor releases the lock


def write_text(path: Path, text: str) -> None:
    """Write-then-rename through a unique temp file in the same directory, so a
    crash leaves the old file or the new one, never half of either."""
    _write(path, "w", text)


def write_bytes(path: Path, data: bytes) -> None:
    """write_text for exact bytes (no encoding, no newline translation)."""
    _write(path, "wb", data)


def _write(path: Path, mode: str, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def write_json(path: Path, data) -> None:
    write_text(path, json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def read_text(path: Path, what: str) -> str:
    """The text of a UTF-8 file. One that cannot be read or decoded is NOT EVALUABLE and names
    the file, the byte and the offset; it is never read with replacement characters."""
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as e:
        raise NotEvaluable(f"{what} {path} is not valid UTF-8 (byte 0x{e.object[e.start]:02x} at offset "
                           f"{e.start}); re-save it as UTF-8") from e
    except OSError as e:
        raise NotEvaluable(f"{what} {path} is unreadable: {e}") from e


def read_json(path: Path, what: str):
    """A missing file is None; a damaged one is NOT EVALUABLE, never {}."""
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError, UnicodeDecodeError) as e:
        raise NotEvaluable(f"{what} {path} is damaged ({e}); fix or restore it") from e


def one_line(value, what: str):
    """``value`` unchanged, or a UsageError when it holds a line break: it becomes one line of a
    Markdown file, where a newline would start a section or an entry of its own."""
    if isinstance(value, str) and re.search(r"[\r\n\v\f\x1c-\x1e\x85  ]", value):
        raise UsageError(f"{what} must be one line (it holds a line break)")
    return value


def comment_safe(text) -> str:
    """Text for inside an HTML comment: one line, no `--`, so no early `-->` and no nested `<!--`.
    Shared by graduation and certs (it was graduate's private helper, imported across modules)."""
    return re.sub(r"-{2,}", "-", re.sub(r"\s+", " ", str(text))).replace("<!-", "<!").strip()


#: The home's data format. Bump it when a ken starts writing something an older ken would misread
#: (a new value in a closed set, a new required field); the older ken then says to upgrade instead of
#: guessing. Recorded in FORMAT_FILE, machine-owned, so config.toml is never rewritten.
FORMAT = 1
FORMAT_FILE = ".ken-format"


def format_of(home: Path):
    """The home's recorded data format: 0 when none is recorded, None when the file cannot be read as
    a whole number (it may be a newer ken's: it is not overwritten)."""
    p = Path(home) / FORMAT_FILE
    if not p.exists():
        return 0
    try:
        return int(p.read_text(encoding="utf-8").strip())
    except (OSError, ValueError, UnicodeDecodeError):
        return None


def check_format(home: Path) -> None:
    """Warn when a newer ken has written this home; record this ken's format when the home has none
    or an older one (never lowers it). A read-only home is left as it is."""
    p = Path(home) / FORMAT_FILE
    have = format_of(home)
    if have is None:                          # there, but not a number this ken reads: never overwritten
        warn(f"warn: {p} does not hold a format number this ken reads; left as it is (a newer ken's?)")
        return
    if have > FORMAT:
        warn(f"warn: this home was written by a newer ken (data format {have}; this ken reads {FORMAT}): what "
             f"it does not know is kept on disk but not read; upgrade ken")
        return
    if have < FORMAT and os.access(home, os.W_OK):
        with contextlib.suppress(OSError):
            write_text(p, f"{FORMAT}\n")


def warn(msg: str) -> None:
    print(msg, file=sys.stderr)


def print_json(data) -> None:
    """A view's data as `--json` prints it: one document, keys in the view's order. Every character
    past ASCII is escaped (``\\uXXXX``), so the document is lossless (a control or bidirectional
    character a ledger holds parses back as itself) and nothing in it can drive the terminal: the
    screen fence would otherwise replace those characters inside the strings."""
    print(json.dumps(_finite(data), indent=1, ensure_ascii=True))


def _finite(v):
    """``v`` with every NaN or infinity made null: JSON has no such number (Python would print a bare
    ``NaN`` that strict parsers refuse), and a value that is not a number is absent, not a measure."""
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if isinstance(v, dict):
        return {k: _finite(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_finite(x) for x in v]
    return v
