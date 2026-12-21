"""`move`: a concept and its history go to another topic (an exam topic
split: the depth on-ramps left the cert topic for a topic of their own). Neither log is rewritten."""
import json

from kenloop import cli
from kenloop.career import config as CC
from kenloop.core import learn as L

from conftest import make_topic, run


def _topic(home, slug, body):
    assert cli.main(["--home", str(home), "plan", slug, "--goal", "g"]) == 0
    (home / "topics" / slug / "syllabus.md").write_text("## Concepts\n" + body)
    assert cli.main(["--home", str(home), "sync", slug]) in (0, 1)


def _cfg(home):
    return CC.load(home)


def _setup(home, capsys):
    _topic(home, "cert", "- exam :: ports :: x\n"
                         "- exam :: embeddings :: deep one :: before:exam:ports :: scope:depth\n"
                         "- exam :: other :: y :: before:exam:embeddings\n")
    _topic(home, "deep", "- vec :: cosine :: z\n")
    _topic(home, "math", "- m :: dot :: d :: before:cert/exam:embeddings\n")
    d = home / "topics" / "cert"
    (d / "questions.md").write_text("## exam:ports\n### Q: p?\n- **A:** p\n- **Type:** recall\n- **Ref:** r\n\n"
                                    "## exam:embeddings\n### Q: e?\n- **A:** e\n- **Type:** recall\n- **Ref:** r\n")
    (d / "foundations").mkdir(exist_ok=True)
    (d / "foundations" / "exam--embeddings.md").write_text("note\n")
    run(home, "record", "cert", "exam:embeddings", "ok", capsys=capsys)
    assert run(home, "record", "cert", "exam:embeddings", "partial", capsys=capsys)[0] == 0
    run(home, "record", "cert", "exam:ports", "ok", capsys=capsys)
    assert L.load_state(_cfg(home), "cert")["concepts"]["exam:embeddings"]["attempts"] == 2
    return d, home / "topics" / "deep"


def test_move_carries_history_and_leaves_the_source_log_alone(home, capsys):
    src, dst = _setup(home, capsys)
    before = (src / "log.jsonl").read_text()
    code, out = run(home, "move", "cert", "exam:embeddings", "deep", "--domain", "vec", capsys=capsys)
    assert code == 0 and "cert/exam:embeddings -> deep/vec:embeddings: 2 log row(s) carried" in out.out
    assert "DRIFT" not in out.err
    assert (src / "log.jsonl").read_text() == before                      # never rewritten
    cert = L.load_state(_cfg(home), "cert")["concepts"]
    deep = L.load_state(_cfg(home), "deep")["concepts"]
    assert "exam:embeddings" not in cert and cert["exam:ports"]["attempts"] == 1
    assert deep["vec:embeddings"]["attempts"] == 2 and deep["vec:embeddings"]["scope"] == "exam"
    rows = [json.loads(x) for x in (dst / "log.jsonl").read_text().splitlines()]
    assert {r["moved_from"] for r in rows} == {"cert/exam:embeddings"}
    line = next(x for x in (dst / "syllabus.md").read_text().splitlines() if "embeddings" in x)
    assert line == "- vec :: embeddings :: deep one"                     # no scope, no link left behind
    assert "- exam :: other :: y :: before:deep/vec:embeddings" in (src / "syllabus.md").read_text()
    assert "- m :: dot :: d :: before:deep/vec:embeddings" in (home / "topics" / "math" / "syllabus.md").read_text()
    assert "## vec:embeddings" in (dst / "questions.md").read_text()
    assert "exam:embeddings" not in (src / "questions.md").read_text()
    assert "## exam:ports" in (src / "questions.md").read_text()
    assert (dst / "foundations" / "vec--embeddings.md").read_text() == "note\n"
    for slug in ("cert", "deep", "math"):
        assert run(home, "rebuild", slug, "--check", capsys=capsys)[0] == 0
        code, out = run(home, "validate", slug, capsys=capsys)
        assert code == 0, out
    assert L.locate(_cfg(home), "cert", "exam:embeddings") == ("deep", "vec:embeddings")
    assert L.locate(_cfg(home), "cert", "exam:ports") == ("cert", "exam:ports")


def test_move_refuses_what_it_cannot_do_honestly(home, capsys):
    _setup(home, capsys)
    assert run(home, "move", "cert", "exam:embeddings", "cert", capsys=capsys)[0] == 64
    assert run(home, "move", "cert", "exam:nope", "deep", capsys=capsys)[0] == 64
    (home / "topics" / "deep" / "syllabus.md").write_text("## Concepts\n- vec :: cosine :: z\n- exam :: embeddings :: q\n")
    run(home, "sync", "deep", capsys=capsys)
    code, out = run(home, "move", "cert", "exam:embeddings", "deep", capsys=capsys)
    assert code == 64 and "already has 'exam:embeddings'" in out.err
    assert L.load_state(_cfg(home), "cert")["concepts"]["exam:embeddings"]["attempts"] == 2   # nothing moved


def test_a_rename_then_a_move_is_followed(home, capsys):
    _setup(home, capsys)
    d = home / "topics" / "cert"
    (d / "syllabus.md").write_text((d / "syllabus.md").read_text().replace(":: embeddings ::", ":: emb ::"))
    assert run(home, "rename", "cert", "exam:embeddings", "exam:emb", capsys=capsys)[0] == 0
    assert run(home, "move", "cert", "exam:emb", "deep", capsys=capsys)[0] == 0
    assert L.locate(_cfg(home), "cert", "exam:embeddings") == ("deep", "exam:emb")
    assert L.load_state(_cfg(home), "deep")["concepts"]["exam:emb"]["attempts"] == 2


# --- move into a lowercase heading, and refusing a damaged marks ledger ------------------------------

def test_a_move_into_a_lowercase_concepts_heading_works(cfg, home, capsys):
    """The parser reads `## concepts` in any case; insert_concepts crashed with StopIteration."""
    make_topic(cfg, home, "a", ["d :: one :: x"])
    L.plan(cfg, "b")
    (home / "topics" / "b" / "syllabus.md").write_text("## concepts\n- e :: two :: y\n")
    L.sync(cfg, "b", quiet=True)
    code, out = run(home, "move", "a", "d:one", "b", capsys=capsys)
    assert code == 0, out.err
    assert "d:one" in L.load_state(cfg, "b")["concepts"]


def test_move_refuses_when_a_marks_ledger_is_damaged(cfg, home, capsys):
    """A damaged marks.jsonl read as 'no mark', so move went ahead and the mark was lost."""
    from kenloop.core import marks as M
    make_topic(cfg, home, "net", ["a :: one :: x"])
    make_topic(cfg, home, "sec", ["c :: three :: z"])
    M.mark(cfg, "net", "a:one", "problem")
    with M._marks_path(cfg, "net").open("a") as f:
        f.write("{half\n")
    code, out = run(home, "move", "net", "a:one", "sec", capsys=capsys)
    assert code == 2 and "marks ledger is damaged" in out.err
    assert not (home / "topics" / "net" / "moves.jsonl").exists()

