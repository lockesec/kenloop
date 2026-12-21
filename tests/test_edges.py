"""part-of / before links: a self-link, a missing target and a cycle fail validate (each was
CLEAN before 2026-10-26: an adversarial run hand-edited all three and talk then looped); a
concept with a history that left the syllabus is warned about, never silently counted."""
import pytest

from kenloop import cli
from kenloop.core import learn as L

from conftest import at, make_topic, run


def _syl(lines):
    return L.parse_syllabus("## Concepts\n" + "".join(f"- {x}\n" for x in lines))


def test_a_clean_graph_has_no_problems():
    assert L.edge_problems(_syl(["net :: a :: x :: part-of:net:b", "net :: b :: y",
                                 "net :: c :: z :: before:net:b"])) == []


@pytest.mark.parametrize("lines,want", [
    (["net :: a :: x :: part-of:net:a"], "links the concept to itself"),
    (["net :: a :: x :: part-of:net:zzz"], "does not have"),
    (["net :: a :: x :: part-of:net:b", "net :: b :: y :: part-of:net:a"], "net:a -> net:b -> net:a"),
    (["net :: a :: x :: before:net:b", "net :: b :: y :: part-of:net:c", "net :: c :: z :: before:net:a"],
     "a cycle"),
])
def test_bad_links_are_named(lines, want):
    probs = L.edge_problems(_syl(lines))
    assert len(probs) == 1 and want in probs[0], probs


def test_a_long_chain_is_checked_without_recursion():
    n = 5000
    lines = [f"d :: c{i} :: x" + (f" :: part-of:d:c{i + 1}" if i < n - 1 else "") for i in range(n)]
    assert L.edge_problems(_syl(lines)) == []
    lines[-1] += " :: part-of:d:c0"
    assert "a cycle" in L.edge_problems(_syl(lines))[0]


def _topic(home, body):
    assert cli.main(["--home", str(home), "plan", "net", "--goal", "g"]) == 0
    syl = home / "topics" / "net" / "syllabus.md"
    syl.write_text("## Concepts\n" + body)
    assert cli.main(["--home", str(home), "sync", "net"]) in (0, 1)


def test_validate_fails_on_a_cycle(home, capsys):
    _topic(home, "- net :: a :: x :: part-of:net:b\n- net :: b :: y :: part-of:net:a\n")
    code, out = run(home, "validate", "net", capsys=capsys)
    assert code == 1 and "a cycle of part-of / before links" in out.out


def test_a_renamed_concept_with_history_is_warned_about(home, capsys):
    _topic(home, "- net :: handshake :: x\n- net :: other :: y\n")
    run(home, "record", "net", "net:handshake", "ok", capsys=capsys)
    (home / "topics" / "net" / "syllabus.md").write_text("## Concepts\n- net :: handshake-3way :: x\n- net :: other :: y\n")
    run(home, "sync", "net", capsys=capsys)
    code, out = run(home, "validate", "net", capsys=capsys)
    assert "net/net:handshake: has a history in the log but is no longer in syllabus.md" in out.err


def test_rename_carries_history_links_and_bank_and_clears_the_ghost(home, capsys):
    _topic(home, "- net :: handshake :: x\n- net :: other :: y :: part-of:net:handshake\n")
    d = home / "topics" / "net"
    (d / "questions.md").write_text((d / "questions.md").read_text() + "\n## net:handshake\n")
    run(home, "record", "net", "net:handshake", "ok", capsys=capsys)
    (d / "syllabus.md").write_text("## Concepts\n- net :: handshake-3way :: x\n- net :: other :: y :: part-of:net:handshake\n")
    code, out = run(home, "rename", "net", "net:handshake", "net:handshake-3way", capsys=capsys)
    assert code == 0 and "net:handshake -> net:handshake-3way" in out.out
    assert "DRIFT" not in out.err                     # it is repairing that drift, not leaving it
    cons = L.load_state(cli_cfg(home), "net")["concepts"]
    assert "net:handshake" not in cons and cons["net:handshake-3way"]["attempts"] == 1
    assert "part-of:net:handshake-3way" in (d / "syllabus.md").read_text()
    assert "## net:handshake-3way" in (d / "questions.md").read_text()
    assert run(home, "rebuild", "net", "--check", capsys=capsys)[0] == 0        # replay agrees: no drift
    code, out = run(home, "validate", "net", capsys=capsys)
    assert code == 0 and "no longer in syllabus.md" not in out.err


def test_rename_refuses_what_it_cannot_do_honestly(home, capsys):
    _topic(home, "- net :: a :: x\n- net :: b :: y\n")
    run(home, "record", "net", "net:b", "ok", capsys=capsys)
    assert run(home, "rename", "net", "net:a", "net:zzz", capsys=capsys)[0] == 64      # new not in syllabus
    assert run(home, "rename", "net", "net:a", "net:b", capsys=capsys)[0] == 64        # old still there
    run(home, "record", "net", "net:a", "ok", capsys=capsys)
    (home / "topics" / "net" / "syllabus.md").write_text("## Concepts\n- net :: b :: y\n")
    code, out = run(home, "rename", "net", "net:a", "net:b", capsys=capsys)
    assert code == 64 and "already has a history of its own" in out.err


def cli_cfg(home):
    from kenloop.career import config as CC
    return CC.load(home)


def test_quiz_asks_the_due_banked_concept_first(home, capsys, monkeypatch):
    """Adversarial run: `due` named rainbows:primary, and the default quiz listed five unbanked
    new concepts instead of it."""
    _topic(home, "".join(f"- net :: c{i} :: x\n" for i in range(8)) + "- net :: due-one :: y\n")
    d = home / "topics" / "net"
    (d / "questions.md").write_text("## net:due-one\n### Q: what?\nA: this\nRef: r\n")
    monkeypatch.setenv("KENLOOP_TODAY", "2030-03-01")
    run(home, "record", "net", "net:due-one", "ok", capsys=capsys)
    monkeypatch.setenv("KENLOOP_TODAY", "2030-04-30")
    code, out = run(home, "quiz", "net", capsys=capsys)
    assert out.out.splitlines()[0].startswith("- net:due-one"), out.out


def test_filler_rows_do_not_open_the_interference_gate():
    """Adversarial run: learn-mode (read-through) rows the same day made a lone unaided answer
    count as 'answered among 3+ other concepts'. A read-through or a dialogue retrieves nothing."""
    day = "2030-03-10"
    target = {"date": day, "concept": "t:x", "result": "ok"}
    filler = [{"date": day, "concept": f"t:f{i}", "result": "ok", "mode": "learn"} for i in range(2)]
    filler.append({"date": day, "concept": "t:g", "result": "ok", "mode": "dialogue"})
    assert not L.interference_ok([target, *filler], "t:x")
    real = [{"date": day, "concept": f"t:r{i}", "result": "miss"} for i in range(3)]
    assert L.interference_ok([target, *real], "t:x")      # real attempts count, right or wrong


def test_a_dialogue_where_the_tutor_told_the_answer_is_at_most_partial():
    top = {"chain": 2, "predict": 2, "limits": 2}
    assert L.rubric_result(top) == "ok"
    assert L.rubric_result(top, hint_depth=3) == "ok"       # gave a fact: still the learner's reasoning
    assert L.rubric_result(top, hint_depth=4) == "partial"   # told the answer
    assert L.rubric_result({"chain": 0, "predict": 0, "limits": 1}, hint_depth=4) == "miss"


def test_a_second_same_day_dialogue_keeps_the_first_grades_evidence(home, capsys):
    """Adversarial run: a second dialogue on the same concept the same day re-fingerprinted the
    (edited) transcript and replaced the graded copy, so the first grade lost its evidence."""
    _topic(home, "- net :: a :: x\n- net :: b :: y\n- net :: c :: z\n")
    def dialogue(text):
        t = L.dialogue_path(cli_cfg(home), "net", "net:a", "2030-03-20")
        t.parent.mkdir(exist_ok=True)
        t.write_text(text)
        assert run(home, "record", "net", "net:a", "ok", "--mode", "dialogue", "--rubric",
                   "chain=2,predict=2,limits=2", "--grader", "g", capsys=capsys)[0] == 0
        return t
    first = dialogue("tutor: why?\nlearner: because\n")
    second = dialogue("tutor: and then?\nlearner: so\n")
    assert first != second and second.name.endswith("-2.md")
    code, out = run(home, "validate", "net", capsys=capsys)
    assert code == 0, out.out


# --- renames: refusing a merge, and every reader seeing one history ----------------------------------

def test_rename_refuses_to_merge_into_an_id_with_only_a_teaching(cfg, home, monkeypatch, capsys):
    """The merge guard read attempts only, so a taught-only id took another's history."""
    make_topic(cfg, home, "net", ["a :: one :: x", "a :: two :: y"])
    at(monkeypatch, "2030-01-01")
    L.record(cfg, "net", "a:one", "ok", quiet=True)
    L.taught(cfg, "net", "a:two", quiet=True)
    (home / "topics" / "net" / "syllabus.md").write_text("## Concepts\n- a :: two :: y\n")
    code, out = run(home, "rename", "net", "a:one", "a:two", capsys=capsys)
    assert code == 64 and "history of its own" in out.err


def _story(cfg, home, monkeypatch, wname, slug="net"):
    """A whole with a piece, three others for an interference day, a dialogue with an open question
    and a partial with a missing piece - every history reader has something to read."""
    w = f"w:{wname}"
    make_topic(cfg, home, slug, [f"w :: {wname} :: x", f"p :: piece :: y :: part-of:{w}",
                            "o :: one :: a", "o :: two :: b", "o :: three :: c"])
    for d, todo in (("2030-01-01", [w, "o:one", "o:two", "o:three"]), ("2030-01-05", [w, "p:piece"]),
                    ("2030-01-12", [w]), ("2030-01-20", [])):
        at(monkeypatch, d)
        for c in todo:
            L.record(cfg, slug, c, "ok", quiet=True)
    L.record(cfg, slug, "p:piece", "miss", quiet=True)
    at(monkeypatch, "2030-01-21")
    L.record(cfg, slug, w, "partial", mode="dialogue", rubric={"chain": 1, "predict": 1, "limits": 1}, grader="g",
             belief={"before": "b", "after": "a"}, open_questions=["what sets its size?"], quiet=True)
    at(monkeypatch, "2030-01-22")
    L.record(cfg, slug, w, "partial", piece="a missing gap", quiet=True)
    at(monkeypatch, "2030-01-25")
    return w


def _rename_w(home, slug, capsys):
    syl = home / "topics" / slug / "syllabus.md"
    syl.write_text(syl.read_text().replace("w :: old ::", "w :: new ::").replace("part-of:w:old", "part-of:w:new"))
    code, _ = run(home, "rename", slug, "w:old", "w:new", capsys=capsys)
    assert code == 0
    capsys.readouterr()


def _readings(cfg, home, capsys, slug):
    from kenloop import loop as LP
    from kenloop.core import branches as B
    from kenloop.core import reviews as RV
    out = {"suspects": RV.suspects(cfg, slug), "graduation": RV.graduation_evidence(cfg, slug),
           "question": [{k: v for k, v in e.items() if k != "argv"} for e in LP.evaluate(cfg, topic=slug)
                        if e["rule"] == "question"],
           "offers": sorted((c["concept"], c["gap"]) for c in B.candidates(cfg, slug)[0])}
    for verb in ("beliefs", "due", "mastery"):
        capsys.readouterr()
        run(home, verb, slug)
        out[verb] = capsys.readouterr().out
    return {k: str(v).replace(slug, "SLUG") for k, v in out.items()}


def test_a_renamed_concept_reads_exactly_as_one_written_under_its_new_name(cfg, home, monkeypatch, capsys):
    """Suspects, interference, graduation, beliefs, open questions and branch offers read the
    old id after a rename (interference_ok went True -> False). Every reader now sees one history."""
    from kenloop.core import reviews as RV
    _story(cfg, home, monkeypatch, "new", slug="direct")
    _story(cfg, home, monkeypatch, "old", slug="renamed")
    _rename_w(home, "renamed", capsys)
    direct, renamed = _readings(cfg, home, capsys, "direct"), _readings(cfg, home, capsys, "renamed")
    assert RV.interference_ok(L.read_log(cfg, "direct")[0], "w:new") and RV.suspects(cfg, "direct")
    assert "fired" in direct["question"]
    differ = [k for k in direct if renamed[k] != direct[k]]
    assert not differ, {k: (direct[k], renamed[k]) for k in differ}


def test_a_decided_branch_offer_stays_decided_after_a_rename(cfg, home, monkeypatch, capsys):
    from kenloop.core import branches as B
    w = _story(cfg, home, monkeypatch, "old")
    offer = next(c for c in B.candidates(cfg, "net")[0] if c["gap"] == "a missing gap")
    B.append(cfg, "net", w, offer["gap"], "tool", "declined", source=offer["source"])
    _rename_w(home, "net", capsys)
    assert not [c for c in B.candidates(cfg, "net")[0] if c["gap"] == "a missing gap"]
    assert all(r["concept"] == "w:new" for r in B.read(cfg)[0])


def test_a_recall_follows_the_rename_of_its_whole_and_pieces(cfg, home, monkeypatch, capsys):
    from kenloop.core import recall as RC
    make_topic(cfg, home, "net", ["w :: old :: x", "p :: bit :: y :: part-of:w:old"])
    at(monkeypatch, "2030-01-01")
    RC.recall(cfg, "net", "w:old", listed="nothing like it")
    assert RC.missed(cfg, "net") == {"p:bit": ("w:old", "2030-01-01")}
    _rename_w(home, "net", capsys)
    assert RC.missed(cfg, "net") == {"p:bit": ("w:new", "2030-01-01")}

