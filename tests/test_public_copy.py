"""What ships is written for its readers: no private tracker ids, review-process tags or agent session
links in the code, tests, docs, skills or changelog. Each of these once leaked into the public copy
(a ticket id beside a fix, "ledger row 62" for where a fix was found, a dated audit tag on every
comment). The reason for a line belongs in the line; where it was found belongs in the private
tracker. The patterns are assembled from pieces so this file does not match itself."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRS = ("src", "tests", "docs", "skills", "examples", ".github")
TEXT = {".py", ".md", ".toml", ".txt", ".yml", ".yaml", ".json", ".sh", ".cfg", ".tex", ".html", ".css"}

D = r"\d"
PATTERNS = {
    "a private tracker id": r"\b" + "XB" + r"-[A-Z]+-" + D + "+",
    "a private tracker step": r"\b3" + D + D + r"\.[a-z]\b",
    "a numbered review-ledger row": r"\b[Ll]edger rows? " + D,
    "a ruling tag": r"\b" + "owner" + r" ruling\b",
    "a dated audit tag": r"\b[Aa]udit " + D + "{4}-" + D + D,
    "a review-run finding id": r"\b(?:good|bad|avg|adv|adversary|newcomer)-" + D + "{3}" + r"\b",
    "an edge-list number": r"\bedge #" + D,
    "an agent attribution": r"(?i)co-authored-by:|claude\.ai/code|noreply@" + "anthropic",
}
RX = {k: re.compile(v) for k, v in PATTERNS.items()}


def shipped():
    files = [p for p in ROOT.glob("*") if p.is_file() and p.suffix in TEXT]
    for d in DIRS:
        files += [p for p in (ROOT / d).rglob("*") if p.is_file() and p.suffix in TEXT]
    me = Path(__file__).resolve()
    return sorted(p for p in files if p.resolve() != me and ".venv" not in p.parts
                  and "__pycache__" not in p.parts and not any(x.endswith(".egg-info") for x in p.parts))


def test_the_scan_reads_the_tree():
    names = {p.relative_to(ROOT).as_posix() for p in shipped()}
    assert {"README.md", "CHANGELOG.md", "src/kenloop/cli.py", "docs/commands.md"} <= names
    assert len(names) > 100


def test_no_private_process_tags_in_what_ships():
    hits = []
    for p in shipped():
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for what, rx in RX.items():
                if rx.search(line):
                    hits.append(f"{p.relative_to(ROOT)}:{n}: {what}: {line.strip()[:100]}")
    assert not hits, "say why in the line, not where it was found:\n" + "\n".join(hits)


def test_each_pattern_still_catches_its_shape():
    """A negative control: every pattern fires on the form it is for, so an empty result means clean."""
    samples = {
        "a private tracker id": "fixed (" + "XB" + "-CC-313)",
        "a private tracker step": "see 3" + "13.q",
        "a numbered review-ledger row": "(ledger" + " row 62)",
        "a ruling tag": "(owner" + " ruling 2026-12-04)",
        "a dated audit tag": "(audit" + " 2026-12-05)",
        "a review-run finding id": "good" + "-007: the clamp",
        "an edge-list number": "(edge" + " #22)",
        "an agent attribution": "Co-Authored-" + "By: someone",
    }
    assert set(samples) == set(RX)
    for what, s in samples.items():
        assert RX[what].search(s), what
