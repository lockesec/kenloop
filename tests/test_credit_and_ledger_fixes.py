"""Regressions from the independent audit of 2026-12-05 (verified findings only). Each test names the
step and the finding it pins."""
from kenloop.core import height as HT
from kenloop.core import learn as L

from conftest import run


def topic(cfg, home, slug, lines):
    L.plan(cfg, slug)
    (home / "topics" / slug / "syllabus.md").write_text("## Concepts\n" + "".join(f"- {x}\n" for x in lines))
    L.sync(cfg, slug, quiet=True)


def at(monkeypatch, day):
    monkeypatch.setenv("KENLOOP_TODAY", day)


# ---- a. a re-teach after a miss never reads fresh; the last review is the real one -------------

def _missed_then_taught(cfg, home, monkeypatch, partial=False):
    topic(cfg, home, "net", ["a :: subnetting :: cidr"])
    at(monkeypatch, "2030-01-01")
    L.record(cfg, "net", "a:subnetting", "ok", quiet=True)
    at(monkeypatch, "2030-01-20")
    if partial:
        L.record(cfg, "net", "a:subnetting", "partial", piece="the mask", quiet=True)
    else:
        L.record(cfg, "net", "a:subnetting", "miss", quiet=True)
    L.taught(cfg, "net", "a:subnetting", quiet=True)


def test_a_miss_taught_again_the_same_day_does_not_read_fresh(cfg, home, monkeypatch, capsys):
    """Ok, miss, taught the same day -> mastery read 'recall now 100% (fresh)'; the taught row
    cleared the re-teach mark and the curve reads 1.0 on any review day."""
    _missed_then_taught(cfg, home, monkeypatch)
    band, text = HT.standing(cfg, "net", "a:subnetting")
    assert band == "missed" and "re-taught" in text
    _, out = run(home, "mastery", "net", capsys=capsys)
    assert "(fresh)" not in out.out


def test_a_partial_with_a_piece_taught_again_does_not_read_fresh(cfg, home, monkeypatch):
    _missed_then_taught(cfg, home, monkeypatch, partial=True)
    assert HT.standing(cfg, "net", "a:subnetting")[0] == "missed"


def test_the_cold_recall_after_the_re_teach_decides_it(cfg, home, monkeypatch):
    _missed_then_taught(cfg, home, monkeypatch)
    at(monkeypatch, "2030-01-21")
    L.record(cfg, "net", "a:subnetting", "ok", quiet=True)
    assert HT.standing(cfg, "net", "a:subnetting")[0] == "fresh"
    assert not L.load_state(cfg, "net")["concepts"]["a:subnetting"].get("retaught")


def test_a_miss_on_the_cold_recall_after_a_re_teach_is_missed_again(cfg, home, monkeypatch):
    _missed_then_taught(cfg, home, monkeypatch)
    at(monkeypatch, "2030-01-21")
    L.record(cfg, "net", "a:subnetting", "miss", quiet=True)
    band, text = HT.standing(cfg, "net", "a:subnetting")
    assert band == "missed" and "missed on 2030-01-21" in text


def test_teaching_an_overdue_concept_keeps_its_real_last_review(cfg, home, monkeypatch):
    """Taught on an overdue concept moved `due` without `interval`, so every reader that took
    last review = due - interval got a date that never happened (and FSRS a wrong elapsed time)."""
    topic(cfg, home, "net", ["a :: one :: x", "a :: two :: y"])
    for d in ("2030-01-01", "2030-01-05"):
        at(monkeypatch, d)
        for c in ("a:one", "a:two"):
            L.record(cfg, "net", c, "ok", quiet=True)
    at(monkeypatch, "2030-06-01")                      # long overdue
    L.taught(cfg, "net", "a:one", quiet=True)
    assert HT.recall_now(cfg, "net", "a:one")[1] == "2030-01-05"
    at(monkeypatch, "2030-06-02")
    for c in ("a:one", "a:two"):
        L.record(cfg, "net", c, "ok", quiet=True)
    cs = L.load_state(cfg, "net")["concepts"]
    # the teaching earned nothing and moved no clock: the same answers on the same days schedule alike
    assert cs["a:one"]["stability"] == cs["a:two"]["stability"]
    assert cs["a:one"]["interval"] == cs["a:two"]["interval"]


def test_state_written_before_the_upgrade_still_reads_its_last_review(cfg, home, monkeypatch):
    """A concepts.json from before last_review was kept falls back to due - interval until rebuilt."""
    topic(cfg, home, "net", ["a :: one :: x"])
    at(monkeypatch, "2030-01-01")
    L.record(cfg, "net", "a:one", "ok", quiet=True)
    state = L.load_state(cfg, "net")
    c = state["concepts"]["a:one"]
    c.pop("last_review")
    L.save_state(cfg, "net", state)
    assert HT.recall_now(cfg, "net", "a:one")[1] == "2030-01-01"


# ---- b. a damaged or drifted holder topic lends nothing, in every view ------------------------

def _lent_from_hi(cfg, home, monkeypatch):
    topic(cfg, home, "hi", ["a :: whole :: x"])
    topic(cfg, home, "lo", ["a :: slice :: x"])
    run(home, "settings", "hi", "--level", "advanced")
    run(home, "settings", "lo", "--level", "beginner")
    at(monkeypatch, "2030-03-01")
    run(home, "link", "hi/a:whole", "lo/a:slice", "--why", "w")
    for d in ("2030-03-01", "2030-03-05", "2030-03-12"):
        at(monkeypatch, d)
        L.record(cfg, "hi", "a:whole", "ok", quiet=True)
    at(monkeypatch, "2030-03-20")


def test_a_sound_holder_lends_its_evidence(cfg, home, monkeypatch):
    _lent_from_hi(cfg, home, monkeypatch)
    n, _label, why, _d = HT.height(cfg, "lo", "a:slice")
    assert n >= 2 and "not lent" not in why


def test_a_damaged_holder_lends_nothing_to_height_and_says_why(cfg, home, monkeypatch):
    """Lens refused a holder with a damaged log, but height (session) still read it as held."""
    _lent_from_hi(cfg, home, monkeypatch)
    with open(home / "topics" / "hi" / "log.jsonl", "a") as f:
        f.write("{not json\n")
    n, _label, why, _d = HT.height(cfg, "lo", "a:slice")
    assert n == 0 and "hi not lent" in why


def test_a_drifted_holder_lends_nothing_to_height(cfg, home, monkeypatch):
    _lent_from_hi(cfg, home, monkeypatch)
    state = L.load_state(cfg, "hi")
    state["concepts"]["a:whole"]["streak"] = 9           # derived state no longer matches the log
    L.save_state(cfg, "hi", state)
    n, _label, why, _d = HT.height(cfg, "lo", "a:slice")
    assert n == 0 and "drifted" in why


def test_session_and_lens_agree_on_a_damaged_holder(cfg, home, monkeypatch, capsys):
    _lent_from_hi(cfg, home, monkeypatch)
    with open(home / "topics" / "hi" / "log.jsonl", "a") as f:
        f.write("{not json\n")
    _, out = run(home, "lens", "lo", capsys=capsys)
    assert "[covered" not in out.out
    assert HT.height(cfg, "lo", "a:slice")[0] == 0


# ---- c. regrade's date is checked in core, so the CLI and MCP both refuse a non-date ------------

def test_regrade_on_a_date_that_does_not_exist_is_a_usage_error_not_a_crash(cfg, home, monkeypatch, capsys):
    topic(cfg, home, "net", ["a :: one :: x"])
    at(monkeypatch, "2030-01-01")
    L.record(cfg, "net", "a:one", "ok", quiet=True)
    code, out = run(home, "regrade", "net", "a:one", "miss", "--why", "w", "--on", "2030-02-30", capsys=capsys)
    assert code == 64 and "internal error" not in out.err and "not a date" in out.err


# ---- e. lens and links: the best holder, the right direction, one key per relation --------------

def _two(cfg, home):
    topic(cfg, home, "alpha", ["d :: two :: x"])
    topic(cfg, home, "beta", ["d :: y :: x"])


def test_a_second_relation_on_a_pair_is_its_own_link(cfg, home, monkeypatch, capsys):
    """State() keyed (a, b) without rel, so a 'before' proposed after a 'related' was swallowed
    and confirming it confirmed the 'related' instead."""
    from kenloop import links as K
    _two(cfg, home)
    at(monkeypatch, "2030-03-01")
    K.link(cfg, "alpha/d:two", "beta/d:y", "w", rel="related", by="tutor")
    K.link(cfg, "alpha/d:two", "beta/d:y", "w", rel="before", by="tutor")
    rels = sorted(v["rel"] for v in K.state(cfg).values())
    assert rels == ["before", "related"]
    K.link(cfg, "alpha/d:two", "beta/d:y", "w", rel="before")          # the learner confirms 'before'
    st = {v["rel"]: v["confirmed"] for v in K.state(cfg).values()}
    assert st == {"before": True, "related": False}


def test_a_before_link_is_directional(cfg, home, monkeypatch, capsys):
    from kenloop import links as K
    _two(cfg, home)
    at(monkeypatch, "2030-03-01")
    K.link(cfg, "alpha/d:two", "beta/d:y", "w", rel="before")
    capsys.readouterr()
    with __import__("pytest").raises(Exception, match="contradicts"):
        K.link(cfg, "beta/d:y", "alpha/d:two", "w", rel="before")


def test_lens_shows_before_from_each_side(cfg, home, monkeypatch, capsys):
    """The target of 'A before B' read 'before A' (backwards)."""
    _two(cfg, home)
    at(monkeypatch, "2030-03-01")
    run(home, "link", "alpha/d:two", "beta/d:y", "--rel", "before", "--why", "w")
    _, out = run(home, "lens", "beta", capsys=capsys)
    line = next(x for x in out.out.splitlines() if "] y" in x or " y (" in x)
    assert "after alpha/d:two" in line and "before alpha" not in line
    _, out = run(home, "lens", "alpha", capsys=capsys)
    assert "before beta/d:y" in out.out


def test_the_lens_prints_its_key_and_links_does_not(cfg, home, monkeypatch, capsys):
    _two(cfg, home)
    _, out = run(home, "lens", "alpha", capsys=capsys)
    assert "key:" in out.out and "fresh / fading / faded" in out.out
    _, out = run(home, "links", capsys=capsys)
    assert "fresh / fading / faded" not in out.out


def test_a_percent_never_disagrees_with_its_band():
    """0.696 printed '70% (faded)'."""
    assert HT.recall_text(0.696, "2030-01-01").endswith("69% (faded)")
    assert HT.recall_text(0.8996, "2030-01-01").endswith("89% (fading)")


def test_the_lens_picks_the_holder_most_likely_still_held(cfg, home, monkeypatch, capsys):
    """The sort key put 'missed' above 'fresh', so the worst holder was shown."""
    topic(cfg, home, "lo", ["a :: slice :: x"])
    topic(cfg, home, "h1", ["a :: whole :: x"])
    topic(cfg, home, "h2", ["a :: whole :: x"])
    run(home, "settings", "lo", "--level", "beginner")
    for t in ("h1", "h2"):
        run(home, "settings", t, "--level", "advanced")
    at(monkeypatch, "2030-03-01")
    for t in ("h1", "h2"):
        run(home, "link", f"{t}/a:whole", "lo/a:slice", "--why", "w")
    for d in ("2030-03-01", "2030-03-05", "2030-03-12"):
        at(monkeypatch, d)
        for t in ("h1", "h2"):
            L.record(cfg, t, "a:whole", "ok", quiet=True)
    at(monkeypatch, "2030-03-13")
    L.record(cfg, "h2", "a:whole", "miss", quiet=True)             # h2 now missed; h1 fresh
    capsys.readouterr()
    _, out = run(home, "lens", "lo", capsys=capsys)
    line = next(x for x in out.out.splitlines() if "slice" in x)
    assert "covered from h1/a:whole" in line and "[covered, fresh]" in line


# ---- f. the small core batch ---------------------------------------------------------------------

def test_a_lone_partial_on_placement_asks_one_more_question():
    """A single partial is undecided, but standing() dropped the probe with no start yet."""
    from kenloop.core import onramp as O
    st = O.standing([{"rung": 2, "result": "partial"}], 5)
    assert st["start"] is None and st["probe"] == 2


def test_height_why_names_a_shallower_recall_that_lifted_it_to_one():
    """H rose 0 -> 1 on a shallower answer but why still read 'nothing recorded yet'."""
    rows = [{"date": "2030-01-01", "concept": "c", "result": "ok", "depth": "exam"}]
    h, why = HT.height_of(rows, "mechanism")
    assert h == 1 and "nothing recorded" not in why


def test_height_why_says_a_hinted_ok_was_not_an_unaided_recall():
    rows = [{"date": "2030-01-01", "concept": "c", "result": "ok", "hint_depth": 2}]
    h, why = HT.height_of(rows, "exam")
    assert "with help" in why and not why.startswith("ok on")


def test_recheck_honors_the_topic_focus(cfg, home, monkeypatch):
    """A faded passed cert hijacked `next --topic other`."""
    from kenloop import loop as LP
    from test_found_in_real_use import _passed_months_ago
    _passed_months_ago(cfg, home, monkeypatch)
    topic(cfg, home, "mine", ["a :: two :: y"])
    assert {e["rule"]: e for e in LP.evaluate(cfg)}["recheck"]["status"] == "fired"
    assert {e["rule"]: e for e in LP.evaluate(cfg, topic="mine")}["recheck"]["status"] != "fired"


def test_sync_clears_a_removed_cluster(cfg, home):
    topic(cfg, home, "net", ["a :: one :: x :: cluster:grp"])
    assert L.load_state(cfg, "net")["concepts"]["a:one"]["cluster"] == "grp"
    (home / "topics" / "net" / "syllabus.md").write_text("## Concepts\n- a :: one :: x\n")
    L.sync(cfg, "net", quiet=True)
    assert not L.load_state(cfg, "net")["concepts"]["a:one"].get("cluster")


def test_record_refuses_mode_teach(cfg, home):
    import pytest
    from kenloop.core.errors import UsageError
    topic(cfg, home, "net", ["a :: one :: x"])
    with pytest.raises(UsageError, match="taught"):
        L.record(cfg, "net", "a:one", "ok", mode="teach", quiet=True)


def test_a_guess_stays_a_guess_after_two_regrades(cfg, home, monkeypatch):
    """Ok(guess) -> miss -> ok lost the guess, so the guessed answer read unaided."""
    topic(cfg, home, "net", ["a :: one :: x"])
    at(monkeypatch, "2030-01-01")
    L.record(cfg, "net", "a:one", "ok", guess=True, quiet=True)
    L.regrade(cfg, "net", "a:one", "miss", "w")
    L.regrade(cfg, "net", "a:one", "ok", "w")
    row = [r for r in L.read_log(cfg, "net")[0] if r.get("concept") == "a:one"][-1]
    assert row["result"] == "ok" and row["guess"] is True


def test_a_legacy_row_without_result_regrades_from_what_it_was(cfg, home, monkeypatch):
    import json
    import pytest
    from kenloop.core.errors import UsageError
    topic(cfg, home, "net", ["a :: one :: x"])
    log = home / "topics" / "net" / "log.jsonl"
    with open(log, "a") as f:
        f.write(json.dumps({"date": "2030-01-01", "concept": "a:one", "correct": False}) + "\n")
    run(home, "rebuild", "net")
    at(monkeypatch, "2030-01-02")
    with pytest.raises(UsageError, match="already miss"):
        L.regrade(cfg, "net", "a:one", "miss", "w", on="2030-01-01")
    fix = L.regrade(cfg, "net", "a:one", "ok", "w", on="2030-01-01")
    assert fix["was"] == "miss"


def test_note_with_a_topic_and_learner_is_refused(cfg, home, capsys):
    topic(cfg, home, "net", ["a :: one :: x"])
    code, out = run(home, "note", "net", "hello", "--learner", capsys=capsys)
    assert code == 64 and "no topic" in out.err


def test_sessions_n_zero_is_refused(cfg, home, capsys):
    code, out = run(home, "sessions", "--n", "0", capsys=capsys)
    assert code != 0 and "1 or more" in out.err


def test_cert_assessment_orphan_flags_are_refused(cfg, home, capsys):
    topic(cfg, home, "net", ["a :: one :: x"])
    code, out = run(home, "cert", "assessment", "net", "--overall", "80", capsys=capsys)
    assert code == 64 and "--source" in out.err


def test_rename_follows_another_topics_before_link(cfg, home, monkeypatch, capsys):
    topic(cfg, home, "net", ["a :: one :: x"])
    topic(cfg, home, "app", ["b :: two :: y :: before:net/a:one"])
    at(monkeypatch, "2030-01-01")
    L.record(cfg, "net", "a:one", "ok", quiet=True)
    (home / "topics" / "net" / "syllabus.md").write_text("## Concepts\n- a :: uno :: x\n")
    code, _ = run(home, "rename", "net", "a:one", "a:uno", capsys=capsys)
    assert code == 0
    assert "before:net/a:uno" in (home / "topics" / "app" / "syllabus.md").read_text()
    assert L.load_state(cfg, "app")["concepts"]["b:two"]["before"] == "net/a:uno"


def test_rename_refuses_to_merge_into_an_id_with_only_a_teaching(cfg, home, monkeypatch, capsys):
    """The merge guard read attempts only, so a taught-only id took another's history."""
    topic(cfg, home, "net", ["a :: one :: x", "a :: two :: y"])
    at(monkeypatch, "2030-01-01")
    L.record(cfg, "net", "a:one", "ok", quiet=True)
    L.taught(cfg, "net", "a:two", quiet=True)
    (home / "topics" / "net" / "syllabus.md").write_text("## Concepts\n- a :: two :: y\n")
    code, out = run(home, "rename", "net", "a:one", "a:two", capsys=capsys)
    assert code == 64 and "history of its own" in out.err


# ---- g. one canonical reader: a renamed concept reads the same as one written that way ----------

def _story(cfg, home, monkeypatch, wname, slug="net"):
    """A whole with a piece, three others for an interference day, a dialogue with an open question
    and a partial with a missing piece - every history reader has something to read."""
    w = f"w:{wname}"
    topic(cfg, home, slug, [f"w :: {wname} :: x", f"p :: piece :: y :: part-of:{w}",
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
    topic(cfg, home, "net", ["w :: old :: x", "p :: bit :: y :: part-of:w:old"])
    at(monkeypatch, "2030-01-01")
    RC.recall(cfg, "net", "w:old", listed="nothing like it")
    assert RC.missed(cfg, "net") == {"p:bit": ("w:old", "2030-01-01")}
    _rename_w(home, "net", capsys)
    assert RC.missed(cfg, "net") == {"p:bit": ("w:new", "2030-01-01")}


def test_only_the_integrity_verbs_read_a_log_raw():
    """Every other reader goes through learn.history (renames, moves, regrades)."""
    import ast
    from pathlib import Path

    import kenloop
    root = Path(kenloop.__file__).parent
    # per function, never per file: a new function in integrity reading raw must be named here
    allowed = {("core/learn.py", "history"),
               ("core/learn.py", "newer_rows"),       # a newer ken's rows, as written: counted, never credited
               ("core/integrity.py", "move"),          # copies the rows as written to the other topic
               ("core/integrity.py", "problems"),      # a transcript is checked on the row as written
               ("core/integrity.py", "validate")}      # reads only the damaged lines
    bad = []
    for p in root.rglob("*.py"):
        rel = p.relative_to(root).as_posix()
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            for n in ast.walk(fn):
                if isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", "")) == "read_log":
                    if (rel, fn.name) not in allowed:
                        bad.append(f"{rel}:{n.lineno} in {fn.name}")
    assert not bad, f"raw log reads outside learn.history / integrity: {sorted(set(bad))}"


# ---- h. ledger durability, one command at a time, a day of grace with no credit -----------------

def test_an_append_after_a_line_with_no_newline_keeps_both_rows(tmp_path):
    """A hand edit left the last line without a newline; the next append joined it and both
    rows read as one damaged line."""
    import json
    from kenloop.core import ledger as LG
    p = tmp_path / "x.jsonl"
    p.write_text(json.dumps({"date": "2020-01-01", "a": 1}))           # no trailing newline
    LG.append(p, {"date": "2020-01-02", "a": 2})
    rows, problems = LG.read(p)
    assert problems == [] and [r["a"] for r in rows] == [1, 2]


def test_a_row_dated_tomorrow_is_read_but_earns_nothing_until_its_day(cfg, home, monkeypatch, capsys):
    """One day of grace for two clocks, NO credit until the date arrives."""
    topic(cfg, home, "t", ["d :: c :: x"])
    at(monkeypatch, "2030-03-06")
    L.record(cfg, "t", "d:c", "ok", quiet=True)                         # another machine, a day ahead
    at(monkeypatch, "2030-03-05")
    rows, problems = L.read_log(cfg, "t")
    assert problems == [] and len(rows) == 1                            # read, not damage
    assert L.history(cfg, "t")[0] == []                                 # but no credit today
    assert run(home, "rebuild", "t")[0] == 0
    assert not L.load_state(cfg, "t")["concepts"]["d:c"].get("attempts")
    at(monkeypatch, "2030-03-06")
    assert run(home, "rebuild", "t")[0] == 0
    assert L.load_state(cfg, "t")["concepts"]["d:c"]["attempts"] == 1
    at(monkeypatch, "2030-03-04")                                       # two days ahead: damage, as before
    assert "more than a day after today" in L.read_log(cfg, "t")[1][0]


def test_the_writer_gets_no_grace(tmp_path, monkeypatch):
    import pytest
    from kenloop.core import ledger as LG
    at(monkeypatch, "2030-03-05")
    with pytest.raises(ValueError, match="after today"):
        LG.append(tmp_path / "x.jsonl", {"date": "2030-03-06"})


def test_a_move_into_a_lowercase_concepts_heading_works(cfg, home, capsys):
    """The parser reads `## concepts` in any case; insert_concepts crashed with StopIteration."""
    topic(cfg, home, "a", ["d :: one :: x"])
    L.plan(cfg, "b")
    (home / "topics" / "b" / "syllabus.md").write_text("## concepts\n- e :: two :: y\n")
    L.sync(cfg, "b", quiet=True)
    code, out = run(home, "move", "a", "d:one", "b", capsys=capsys)
    assert code == 0, out.err
    assert "d:one" in L.load_state(cfg, "b")["concepts"]


def test_a_second_command_in_the_same_home_waits_then_refuses(cfg, home, monkeypatch, capsys):
    """The CLI and ken-mcp could each read, decide and write concepts.json at once."""
    import pytest
    fcntl = pytest.importorskip("fcntl")
    import os
    topic(cfg, home, "t", ["d :: c :: x"])
    monkeypatch.setenv("KENLOOP_LOCK_WAIT", "0.2")
    fd = os.open(home, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)                                  # someone else's command
        code, out = run(home, "record", "t", "d:c", "ok", capsys=capsys)
        assert code == 2 and "still running" in out.err
        assert L.read_log(cfg, "t")[0] == []                            # nothing written
    finally:
        os.close(fd)
    assert run(home, "record", "t", "d:c", "ok", capsys=capsys)[0] == 0


def test_two_processes_recording_at_once_leave_no_drift(cfg, home, tmp_path):
    """The lock's point, end to end: two real `ken` processes appending to one topic at the same
    moment leave a log and a concepts.json that agree."""
    import subprocess
    import sys
    topic(cfg, home, "t", [f"d :: c{i} :: x" for i in range(8)])
    env = {**__import__("os").environ, "KENLOOP_HOME": str(home), "KENLOOP_TODAY": "2030-03-05",
           "PYTHONPATH": str(__import__("pathlib").Path(L.__file__).parents[2])}
    procs = [subprocess.Popen([sys.executable, "-m", "kenloop", "record", "t", f"d:c{i}", "ok"], env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) for i in range(8)]
    errs = [p.communicate(timeout=60)[1].decode() for p in procs]
    assert all(p.returncode == 0 for p in procs), errs
    assert len(L.read_log(cfg, "t")[0]) == 8
    assert L.audit(cfg, "t") == ([], [])


# ---- i. printout: a failed PDF is never "unchanged"; CRLF; inline code; //host links -------------

def test_a_failed_pdf_render_is_tried_again_not_called_unchanged(cfg, home, monkeypatch, capsys):
    """A failing browser left the old PDF; the next run said 'unchanged, left alone'."""
    import os
    import subprocess
    from kenloop import printout as P
    topic(cfg, home, "t", ["d :: c :: x"])
    d = home / "topics" / "t" / "print"
    d.mkdir(parents=True)
    (d / "s.md").write_text("# One\n\nfirst\n")
    (d / "s.pdf").write_bytes(b"%PDF old")
    os.utime(d / "s.pdf", (1, 1))                                       # an old render
    monkeypatch.setattr(P.shutil, "which", lambda name: "/fake/" + name)

    def broken(argv, **kw):
        raise subprocess.CalledProcessError(1, argv, stderr=b"chrome: cannot open display")
    monkeypatch.setattr(P.subprocess, "run", broken)
    code, out = run(home, "print", "t", "--pdf", capsys=capsys)
    assert code == 2 and "cannot open display" in out.out and "out of date" in out.out
    code, out = run(home, "print", "t", "--pdf", capsys=capsys)        # the page is unchanged, the PDF is not
    assert code == 2 and "unchanged" not in out.out


def test_printout_renders_crlf_inline_code_comments_and_refuses_host_relative_links():
    from kenloop import printout as P
    assert P.page("# T\r\n\r\n- a\r\n- b\r\n") == P.page("# T\n\n- a\n- b\n")
    assert "&lt;!-- kept --&gt;" in P.render("use `<!-- kept -->` to hide a line <!-- gone -->")
    assert "gone" not in P.render("use `<!-- kept -->` to hide a line <!-- gone -->")
    assert "<a " not in P.render("[x](//evil.example/a)") and "<a " in P.render("[x](notes/a.html)")


# ---- j. career correctness ------------------------------------------------------------------------

def test_an_equivalent_never_covers_through_a_do_not_claim_anchor(cfg):
    from kenloop.career import ats
    cfg.equivalence = {"openapi": "rest"}
    cfg.do_not_claim = {"rest"}
    rep = ats.coverage("Document REST with OpenAPI", "Built REST services", "## Held\n- REST services", cfg,
                       ats.load_lexicon(cfg))
    assert rep["equiv"] == []


def test_or_groups_merge_transitively():
    """Three groups where the third joins the first two left two groups."""
    from kenloop.career import ats

    class Lex:
        def forms(self, t):
            return [t]
    groups = ats.or_groups("aa or bb; cc or dd; bb or cc", ["aa", "bb", "cc", "dd"], Lex())
    assert groups == [["aa", "bb", "cc", "dd"]]


def test_a_foreign_city_with_a_state_like_code_is_not_us():
    from kenloop.career import wants as W
    for loc in ("Berlin, DE", "Bengaluru, IN", "Tel Aviv, IL", "Remote (DE)"):
        assert not W._us_evidence({"location": loc}), loc
    for loc in ("Austin, TX", "Remote - CA", "Wilmington, DE", "Chicago, IL", "MA 02110"):
        assert W._us_evidence({"location": loc}), loc


def test_a_long_title_still_makes_a_safe_role_slug_with_its_suffix():
    from kenloop.career import roles as R
    from kenloop.core import home as H
    title = "Senior Principal Staff Detection Engineer " * 4
    a, b = R.role_slug("Acme", title), R.role_slug("Acme", title + "II")
    assert len(a) <= 100 and a != b and H.safe_name(a, "x")
    s = R.role_slug("Acme", title, "1234567890")
    assert len(s) <= 100 and s.endswith("-1234567890") and H.safe_name(s, "x")
    assert R.role_slug("Acme", "SOC Analyst") == "acme-soc-analyst"           # short slugs unchanged


def test_iso_day_refuses_impossible_dates_and_huge_epochs():
    from kenloop.career import sources as S
    assert S.iso_day("2026-02-30") is None and S.iso_day(float("inf")) is None and S.iso_day(1e20) is None
    assert S.iso_day("2026-10-20T14:03:00-04:00") == "2026-10-20"


def test_icims_listing_reads_upper_case_anchors_and_keeps_other_query_parameters():
    from kenloop.career import sources as S
    page = ('<a href="https://careers-x.icims.com/jobs/1234/analyst/job?in_iframe=1&amp;mode=view" '
            'class="iCIMS_Anchor"><h3>Analyst</h3></A> trailing <b>noise</b> </a>')
    got = S.icims_listing(page, "careers-x.icims.com")[0]
    assert got and got[0][1] == "https://careers-x.icims.com/jobs/1234/analyst/job?mode=view"
    assert got[0][2] == "Analyst"


def test_near_is_a_word_not_a_substring(cfg):
    from kenloop.career import digest as D
    assert D.place({"location": "Lake Forest, IL", "workplace": "onsite"}, ["lake"])[0] is True   # control
    assert D.place({"location": "Blakeley, MN", "workplace": "onsite"}, ["lake"])[0] is False


def test_profile_years_must_be_a_finite_number_of_zero_or_more(cfg):
    import pytest
    from kenloop.career import digest as D
    from kenloop.core.errors import NotEvaluable
    for bad in ("nan", "inf", -3):
        cfg.profile = {"years": bad}
        with pytest.raises(NotEvaluable):
            D.profile_years(cfg)
    cfg.profile = {"years": 4}
    assert D.profile_years(cfg) == 4.0


def test_held_wraps_reads_setext_headings_and_rules():
    from kenloop.career import facts as F
    assert F.held_wraps("# Me\n\nHeld\n----\n- Python and\n  Bash\n\nOther\n-----\n- x\n  y\n") == [(6, "and", "Bash")]
    assert F.held_wraps("## Held\n- a b\n---\n- c\n") == []


def test_build_refuses_a_cover_that_is_not_tex(cfg, home):
    import pytest
    from kenloop.career import build as B
    from kenloop.core.errors import UsageError
    (home / "resumes").mkdir(exist_ok=True)
    (home / "resumes" / "r.tex").write_text("x")
    (home / "resumes" / "c.md").write_text("x")
    with pytest.raises(UsageError, match="not a .tex"):
        B.sources(cfg, "s", {"resume": "resumes/r.tex"}, cover="resumes/c.md")


def test_build_does_not_check_a_pdf_its_tools_could_not_read(cfg, home, capsys):
    """A failed pdfinfo/pdftotext read as '? page(s), nothing wrong'."""
    import subprocess
    from kenloop.career import build as B
    from kenloop.career import roles as R
    (home / "resumes").mkdir(exist_ok=True)
    (home / "resumes" / "resume-x.tex").write_text("\\\\item one\n")
    slug = "acme-analyst"
    R.save(cfg, slug, {"company": "Acme", "role": "Analyst", "status": "scored", "resume": "resumes/resume-x.tex"}) \
        if hasattr(R, "save") else None

    def run(argv):
        if "compile" in argv:
            out = argv[argv.index("--outdir") + 1]
            open(f"{out}/resume-x.pdf", "wb").write(b"%PDF")
            return subprocess.CompletedProcess(argv, 0, "", "")
        return subprocess.CompletedProcess(argv, 1, "", "Syntax Error: Couldn't read xref table")
    B.build(cfg, slug, outdir="out", run=run, tool=lambda n: "/fake/" + n)
    out = capsys.readouterr().out
    assert "NOT checked" in out and "xref" in out


def test_editing_a_lexicon_makes_the_demand_digest_stale(cfg, home):
    """Inputs_digest hashed facts, config and roles but not the lexicons that decide claimable."""
    from kenloop.career import demand as DM
    (home / "lexicons").mkdir(exist_ok=True)
    (home / "mine.toml").write_text('[terms]\nweb = ["oauth"]\n')
    cfg.user_lexicon = "mine.toml"
    before = DM.inputs_digest(cfg)
    (home / "mine.toml").write_text('[terms]\nweb = ["oauth", "saml"]\n')
    assert DM.inputs_digest(cfg) != before


# ---- o. a depth asserted deeper than the line's setting: kept, counted, marked --

def test_a_deeper_asserted_depth_is_kept_and_marked(cfg, home, monkeypatch, capsys):
    topic(cfg, home, "net", ["a :: one :: x :: depth:exam", "a :: two :: y"])
    for d in ("2030-01-01", "2030-01-09"):
        at(monkeypatch, d)
        L.record(cfg, "net", "a:one", "ok", depth="first-principles", quiet=True)
        L.record(cfg, "net", "a:two", "ok", depth="first-principles", quiet=True)      # no setting: no mark
    rows = {r["concept"]: r for r in L.history(cfg, "net")[0]}
    assert rows["a:one"]["above_setting"] == "exam" and rows["a:one"]["depth"] == "first-principles"
    assert "above_setting" not in rows["a:two"]
    h, why = HT.height_of([r for r in L.history(cfg, "net")[0] if r["concept"] == "a:one"], "first-principles")
    assert h >= 2 and "deeper than the line's exam setting" in why                    # counted, and said
    capsys.readouterr()
    run(home, "mastery", "net")
    out = capsys.readouterr().out
    line1 = next(x for x in out.splitlines() if "a:one" in x)
    line2 = next(x for x in out.splitlines() if "a:two" in x)
    assert "asked deeper than the line's depth setting" in line1 and "deeper" not in line2


def test_a_hand_written_above_setting_must_be_shallower_than_the_row():
    import pytest
    with pytest.raises(ValueError, match="above_setting"):
        L._check_row({"date": "2030-01-01", "concept": "a:one", "result": "ok", "depth": "exam",
                      "above_setting": "mechanism"})


# ---- k. career security hardening -----------------------------------------------------------------

def test_a_redirect_to_loopback_is_refused_and_plain_http_is_never_fetched(monkeypatch):
    """A 302 from a board to http://localhost/secret was followed and read."""
    import http.server
    import threading
    import urllib.request

    import pytest
    from kenloop.career import sources as S

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/board":
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/secret")
                self.end_headers()
            else:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"secret": true}')

        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        port = srv.server_port
        with pytest.raises(S.UnsafeURL, match="only https"):
            S._get_json(f"http://127.0.0.1:{port}/board")
        with pytest.raises(S.UnsafeURL, match="loopback"):
            S.check_url(f"https://127.0.0.1:{port}/board")
        # the redirect check itself, with the first hop allowed: the Location is refused
        monkeypatch.setattr(S, "check_url", lambda url, host=None: None if host is None else
                            (_ for _ in ()).throw(S.UnsafeURL("redirect refused")))
        req = urllib.request.Request(f"http://127.0.0.1:{port}/board")
        with pytest.raises(S.UnsafeURL, match="redirect refused"):
            S._open(req)
    finally:
        srv.shutdown()


def test_check_url_refuses_another_host_and_credentials(monkeypatch):
    import pytest
    from kenloop.career import sources as S
    monkeypatch.setattr(S, "_host_is_public", lambda h: True)
    S.check_url("https://boards.example.com/a", "boards.example.com")
    with pytest.raises(S.UnsafeURL, match="refused"):
        S.check_url("https://elsewhere.example.com/a", "boards.example.com")
    with pytest.raises(S.UnsafeURL, match="credentials"):
        S.check_url("https://u:p@boards.example.com/a")


def test_a_workday_path_that_could_leave_the_site_is_not_followed(monkeypatch):
    from kenloop.career import sources as S
    calls = []

    def post(url, payload):
        return {"total": 3, "jobPostings": [{"title": "A", "externalPath": "/job/Denver/A_R1"},
                                            {"title": "B", "externalPath": "//evil.example/x"},
                                            {"title": "C", "externalPath": "/job/../../admin"}]} \
            if payload.get("offset", 0) == 0 else {"jobPostings": []}

    def get(url):
        calls.append(url)
        return {"jobPostingInfo": {"jobDescription": "x"}}
    monkeypatch.setattr(S, "_post_json", post)
    monkeypatch.setattr(S, "_get_json", get)
    got, _total = S._workday("acme", {"host": "acme.wd1.myworkdayjobs.com", "site": "External"}, "")
    titles = [p["title"] for p in got]
    assert titles == ["A"] and all("evil" not in c and ".." not in c for c in calls)


def test_latex_input_outside_the_resume_folder_is_not_inlined(tmp_path):
    """\\input{../outside} inlined a file from outside the resume's folder."""
    from kenloop.career import ats
    (tmp_path / "secret.tex").write_text("TOPSECRET")
    d = tmp_path / "resumes"
    d.mkdir()
    (d / "part.tex").write_text("inside")
    (d / "r.tex").write_text("\\input{part}\n\\input{../secret}\n\\input{" + str(tmp_path / "secret") + "}\n")
    text, files = ats.expand_tex(d / "r.tex")
    assert "inside" in text and "TOPSECRET" not in text and files == [d / "part.tex"]


def test_digest_lines_escape_board_text_and_link_only_http():
    from kenloop.career import digest as D
    import datetime
    r = {"title": "Analyst](javascript:alert(1)", "url": "javascript:alert(1)", "org": "Acme | Evil",
         "where": "remote", "reason": "", "pay": "-", "flag": "", "new": True, "posted": None}
    line = D._line(r, datetime.date(2030, 1, 1))
    import re
    assert not re.search(r"(?<!\\)\]\(", line) and "Acme \\| Evil" in line       # no live link, | escaped
    assert line.count(" | ") >= 4                     # the table keeps its columns


# ---- l. doctor noise, held_vs_study, pbq ------------------------------------------------------------

def test_a_concept_name_inside_a_longer_capitalised_name_does_not_match():
    from kenloop.career import graduate as G
    line = "SentinelOne owner: Singularity Control, Ranger"
    assert G._only_inside_a_longer_name("Singularity", line)
    assert not G._only_inside_a_longer_name("Docker", "Docker, Kubernetes")
    assert not G._only_inside_a_longer_name("Singularity", "Singularity Control and the singularity itself")


def test_pbq_is_a_question_type_and_the_mcp_list_matches():
    from kenloop import mcp_server as M
    assert "pbq" in L.QTYPES and tuple(M.QTYPES) == tuple(L.QTYPES)


def test_a_heuristic_warning_is_said_once(capsys):
    from kenloop.career import ats
    ats._WARNED.discard("warn: probe once")
    ats._warn("probe once")
    ats._warn("probe once")
    assert capsys.readouterr().err.count("probe once") == 1


# ---- k, after the independent security review of 3aa6d19 ----------------------------------------

def test_the_workday_path_check_is_linear_and_reads_decoded_dot_segments():
    import time
    from kenloop.career import sources as S
    t = time.monotonic()
    assert not S._workday_path_ok("/" + "a" * 5000 + "!")                   # was exponential: hung the fetch
    assert time.monotonic() - t < 0.5
    for bad in ("/job/.%2e/admin", "/job/%2e./x", "/job/a%5cb", "/job/a%252fb", "/job/a%2fb", "//e/x", "/job/../x"):
        assert not S._workday_path_ok(bad), bad
    assert S._workday_path_ok("/job/Denver/Sr-Eng%20II_R9")


def test_non_global_addresses_are_not_public(monkeypatch):
    import socket
    from kenloop.career import sources as S
    for addr, ok in (("100.64.0.1", False), ("64:ff9b::7f00:1", False), ("::ffff:127.0.0.1", False),  # publish-gate: allow=private-ip
                     ("8.8.8.8", True)):
        fam = socket.AF_INET6 if ":" in addr else socket.AF_INET
        monkeypatch.setattr(socket, "getaddrinfo", lambda *a, _x=addr, _f=fam, **k: [(_f, 1, 6, "", (_x, 443))])
        assert S._host_is_public("board.example") is ok, addr


def test_a_link_with_table_or_markup_characters_is_text():
    from kenloop.career import roles as R
    assert R.md_link("t", "https://a.com/x|y|z") == "t"
    assert R.md_link("t", "https://a.com/x?a=1&b=2#f") == "[t](https://a.com/x?a=1&b=2#f)"


def test_a_tracked_title_in_the_digest_is_escaped():
    import inspect
    from kenloop.career import digest as D
    src = inspect.getsource(D)
    assert "- {r['org']}: {r['title']}" not in src                         # the one raw site the review found


# ---- q. the memo's UNVERIFIED items, verified 2026-12-05 --------------------------------------

def test_a_note_with_a_line_break_cannot_forge_a_dated_section(cfg, home, capsys):
    """`note --learner $'real\\n## 2030-01-01\\n- forged'` wrote a dated heading of its own."""
    code, out = run(home, "note", "--learner", "real\n## 2030-01-01\n- forged", capsys=capsys)
    assert code == 64 and "one line" in out.err
    assert not (home / "learner.md").exists()


def test_a_profile_that_is_not_utf8_is_named_as_a_read(cfg, home, capsys):
    """A non-UTF-8 profile.md or learner.md read as 'text that cannot be WRITTEN', no file named."""
    (home / "profile.md").write_bytes(b"# P\n\xff\n")
    code, out = run(home, "profile", capsys=capsys)
    assert code == 2 and "profile.md" in out.err and "not valid UTF-8" in out.err
    (home / "learner.md").write_bytes(b"x\xff\n")
    code, out = run(home, "note", "--learner", "hi", capsys=capsys)
    assert code == 2 and "learner.md" in out.err


def test_taught_help_says_the_cold_recall_is_scheduled(home, capsys):
    """`taught --help` said 'no schedule'; taught schedules the first cold recall."""
    import argparse
    from kenloop import cli
    subs = [a for a in cli.build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    listing = [c.help for s in subs for c in s._choices_actions if c.dest == "taught"][0]
    assert "no schedule" not in listing and "cold" in listing


def test_the_assessment_record_counts_only_exam_like_answers(cfg, home, monkeypatch, capsys):
    """The record's percent counted same-day repeats, hinted answers and read-throughs as right:
    three misses, each followed by a right repeat the same day, read 50% where an exam reads 0%."""
    from kenloop import certs
    topic(cfg, home, "c", ["net :: Ports :: numbers"])
    for d in ("2030-01-01", "2030-01-02", "2030-01-03"):
        at(monkeypatch, d)
        L.record(cfg, "c", "net:ports", "miss", quiet=True)
        L.record(cfg, "c", "net:ports", "ok", quiet=True)               # a repeat: seen today
    at(monkeypatch, "2030-01-04")
    L.record(cfg, "c", "net:ports", "ok", hint_depth=2, quiet=True)     # hinted: not exam-like
    L.record(cfg, "c", "net:ports", "ok", mode="learn", quiet=True)     # a read-through
    capsys.readouterr()
    certs.record_assessment(cfg, "c", "Vendor", ["net=0"])
    line = next(x for x in capsys.readouterr().out.splitlines() if x.strip().startswith("net"))
    assert "0% of 3" in line and "agree" in line


def test_a_taught_concept_due_for_its_first_recall_is_due_in_quiz_order_too(cfg, home, monkeypatch):
    """Due listed a taught concept on its first cold recall day; quiz ranked it with the
    never-studied ones (its rule read attempts only) and `fresh` counted it as never studied."""
    from kenloop.core import quiz as QZ
    from kenloop import loop
    topic(cfg, home, "v", ["a :: Alpha :: x", "b :: Beta :: y"])
    (home / "topics" / "v" / "questions.md").write_text(
        "## a:alpha\n### Q: q1\n- **A:** a\n- **Type:** recall\n- **Ref:** r\n\n"
        "## b:beta\n### Q: q2\n- **A:** b\n- **Type:** recall\n- **Ref:** r\n")
    at(monkeypatch, "2030-01-01")
    L.taught(cfg, "v", "b:beta", quiet=True)
    at(monkeypatch, "2030-01-02")
    state = L.load_state(cfg, "v")
    assert [cid for cid, _c in L.due_list(cfg, "v")] == ["b:beta"]
    assert QZ.select(state, n=2, bank_=L.load_bank(cfg, "v"))[0] == "b:beta"
    fresh = next(r for r in loop.evaluate(cfg) if r["rule"] == "fresh")
    assert fresh["detail"].startswith("1 banked")         # alpha only: beta was taught


def test_a_taught_concept_above_the_start_no_longer_waits_to_be_taught(cfg, home):
    """Graph.waits said 'taught first' for a concept above the start that WAS taught (no note)."""
    from kenloop.core import graph as G
    L.plan(cfg, "t")
    (home / "topics" / "t" / "syllabus.md").write_text(
        "## Path\n\n0. **ground** - g\n1. **one** - o\n2. **two** - t\n\n## Concepts\n- two :: Deep :: d\n")
    L.sync(cfg, "t", quiet=True)
    assert run(home, "place", "t", "--start", "0")[0] == 0
    assert any("taught first" in w for w in G.waits(G.build(cfg, "t"), G.build(cfg, "t").nodes["two:deep"]))
    L.taught(cfg, "t", "two:deep", quiet=True)
    t = G.build(cfg, "t")
    assert not any("taught first" in w for w in G.waits(t, t.nodes["two:deep"]))


def test_mastery_names_a_bank_heading_with_no_question_as_unbanked(cfg, home, monkeypatch, capsys):
    """A `## cid` heading with no question made views.mastery read the concept as banked."""
    topic(cfg, home, "m", ["a :: Alpha :: x"])
    (home / "topics" / "m" / "questions.md").write_text("## a:alpha\n")
    for d in ("2030-01-01", "2030-01-05", "2030-01-15"):
        at(monkeypatch, d)
        L.record(cfg, "m", "a:alpha", "ok", quiet=True)
    _, out = run(home, "mastery", "m", capsys=capsys)
    assert "no banked question" in out.out


def test_a_guess_or_a_repeat_does_not_lift_an_overruled_solid_mark(cfg, home, monkeypatch):
    """Marks.overruled let a guessed or looked-up ok, or a same-day repeat, lift the miss that
    outweighed a solid mark, and read rows in file order rather than by day."""
    from kenloop.core import marks as M
    topic(cfg, home, "k", ["a :: Alpha :: x"])
    at(monkeypatch, "2030-01-01")
    M.mark(cfg, "k", "a:alpha", "solid")
    at(monkeypatch, "2030-01-02")
    L.record(cfg, "k", "a:alpha", "miss", quiet=True)
    L.record(cfg, "k", "a:alpha", "ok", quiet=True)                     # same-day repeat
    assert M.overruled(cfg, "k") == {"a:alpha": "2030-01-02"}
    at(monkeypatch, "2030-01-03")
    L.record(cfg, "k", "a:alpha", "ok", guess=True, quiet=True)
    assert M.overruled(cfg, "k") == {"a:alpha": "2030-01-02"}
    at(monkeypatch, "2030-01-04")
    L.record(cfg, "k", "a:alpha", "ok", lookup=True, quiet=True)
    assert "a:alpha" in M.overruled(cfg, "k")
    at(monkeypatch, "2030-01-05")
    L.record(cfg, "k", "a:alpha", "ok", quiet=True)
    assert M.overruled(cfg, "k") == {}


def test_overruled_reads_the_log_by_day(cfg, home, monkeypatch):
    from kenloop.core import marks as M
    topic(cfg, home, "k", ["a :: Alpha :: x"])
    at(monkeypatch, "2030-01-01")
    M.mark(cfg, "k", "a:alpha", "solid")
    log = home / "topics" / "k" / "log.jsonl"
    log.write_text('{"date": "2030-01-05", "concept": "a:alpha", "correct": true, "result": "ok"}\n'
                   '{"date": "2030-01-03", "concept": "a:alpha", "correct": false, "result": "miss"}\n')
    at(monkeypatch, "2030-01-06")
    assert M.overruled(cfg, "k") == {}          # the success on the 5th came after the miss on the 3rd


def test_sessions_names_a_damaged_journal_line(cfg, home, monkeypatch, capsys):
    """`ken sessions` read past a damaged sessions.jsonl line; its totals then left it out unsaid."""
    topic(cfg, home, "j", ["a :: Alpha :: x"])
    assert run(home, "close", "j", "--three", "one", "--minutes", "20")[0] == 0
    with (home / "sessions.jsonl").open("a") as f:
        f.write("{not json\n")
    code, out = run(home, "sessions", capsys=capsys)
    assert code == 2 and "NOT EVALUABLE row: sessions.jsonl" in out.out


def test_the_session_scaffold_says_when_damaged_lines_were_left_out(cfg, home, capsys):
    topic(cfg, home, "j", ["a :: Alpha :: x"])
    L.record(cfg, "j", "a:alpha", "ok", quiet=True)
    with (home / "topics" / "j" / "log.jsonl").open("a") as f:
        f.write("{not json\n")
    capsys.readouterr()
    run(home, "print", "j", "--scaffold", "session", capsys=None)
    assert "damaged line(s) in the study log" in capsys.readouterr().err


# ---- q. drift the duplication census found (2026-12-05) ----------------------------------------

def test_a_tutor_gap_follows_a_rename_and_a_move(cfg, home, monkeypatch, capsys):
    """Tutor_gaps.jsonl rows kept the id they were written under: after a rename the gap named a
    dead id, and after a move it stayed in the old topic."""
    from kenloop import gaps as GP
    topic(cfg, home, "net", ["a :: one :: x", "b :: two :: y"])
    topic(cfg, home, "sec", ["c :: three :: z"])
    GP.gap(cfg, "net", "a:one", "skipped the mask")
    GP.gap(cfg, "net", "b:two", "no example")
    (home / "topics" / "net" / "syllabus.md").write_text("## Concepts\n- a :: uno :: x\n- b :: two :: y\n")
    assert run(home, "rename", "net", "a:one", "a:uno")[0] == 0
    assert run(home, "move", "net", "b:two", "sec")[0] == 0
    got = {(r["topic"], r["concept"]) for r in GP.rows(cfg)}
    assert got == {("net", "a:uno"), ("sec", "b:two")}
    assert GP.latest(cfg, "sec")[1] == 1


def test_a_promotion_follows_a_rename(cfg, home):
    """Promotions.jsonl kept the old id: a renamed interest concept silently lost its promotion."""
    from kenloop.career import promote as PM
    topic(cfg, home, "fun", ["a :: one :: x"])
    (home / "topics" / "fun" / "promotions.jsonl").write_text(
        '{"date": "2030-01-01", "event": "promote", "concept": "a:one", "why": "w", "terms": ["x"]}\n')
    (home / "topics" / "fun" / "syllabus.md").write_text("## Concepts\n- a :: uno :: x\n")
    assert run(home, "rename", "fun", "a:one", "a:uno")[0] == 0
    assert PM.promoted(cfg, "fun") == {"a:uno"}


def test_a_mark_goes_with_its_concept_when_it_moves(cfg, home):
    """Marks.dated followed renames but not moves: the mark stayed behind under a dead id."""
    from kenloop.core import marks as M
    topic(cfg, home, "net", ["a :: one :: x"])
    topic(cfg, home, "sec", ["c :: three :: z"])
    M.mark(cfg, "net", "a:one", "problem")
    assert run(home, "move", "net", "a:one", "sec")[0] == 0
    assert M.current(cfg, "net") == {}
    assert M.current(cfg, "sec") == {"a:one": "problem"}


def test_a_damaged_strict_ledger_does_not_stop_doctor_half_way(cfg, home, capsys):
    """A damaged focus.jsonl (strict) raised out of the doctor seam: doctor stopped mid-way and
    the checks after it never ran."""
    topic(cfg, home, "net", ["a :: one :: x"])
    (home / "focus.jsonl").write_text("{broken\n")
    code, out = run(home, "doctor", capsys=capsys)
    assert code == 2
    assert "NOT EVALUABLE" in out.out and "focus" in out.out
    assert "checked " in out.out          # the summary line: doctor ran to the end


def test_a_posting_path_with_a_tilde_is_read_from_home(cfg, monkeypatch, tmp_path):
    """Commands._read_jd opened `~/jd.txt` literally (a raw open); every other path expands ~."""
    from kenloop.career import commands as CM
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "jd.txt").write_text("We need Python and SQL.\n")
    assert CM._read_jd("~/jd.txt")


# ---- q. the independent review of p+q (2026-12-05) ---------------------------------------------

def _newer_middle(cfg, home, monkeypatch):
    """Three same-day ok answers on a:one; the middle one written by a newer ken (mode 'oral')."""
    import json
    topic(cfg, home, "net", ["a :: one :: x"])
    topic(cfg, home, "sec", ["c :: three :: z"])
    at(monkeypatch, "2030-01-01")
    log = home / "topics" / "net" / "log.jsonl"
    rows = [{"date": "2030-01-01", "concept": "a:one", "correct": True, "result": "ok", "mode": m}
            for m in ("practice", "oral", "practice")]
    log.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return log


def test_a_newer_kens_row_keeps_its_place_when_regrades_are_matched(cfg, home, monkeypatch):
    """The regrade of 'answer 2 that day' was meant for the newer ken's row; this ken
    dropped that row and applied the regrade to answer 3."""
    import json
    _newer_middle(cfg, home, monkeypatch)
    (home / "topics" / "net" / "regrades.jsonl").write_text(json.dumps(
        {"date": "2030-01-01", "concept": "a:one", "on": "2030-01-01", "n": 2, "result": "miss", "was": "ok",
         "by": "tutor", "why": "oral slip"}) + "\n")
    rows = L.history(cfg, "net")[0]
    assert [r["result"] for r in rows] == ["ok", "ok"]          # answers 1 and 3, neither regraded


def test_move_refuses_a_concept_with_a_newer_kens_rows(cfg, home, monkeypatch, capsys):
    """Move copied only the rows this ken reads and hid the newer one behind moves.jsonl."""
    log = _newer_middle(cfg, home, monkeypatch)
    before = log.read_text()
    code, out = run(home, "move", "net", "a:one", "sec", capsys=capsys)
    assert code == 2 and "newer ken" in out.err
    assert log.read_text() == before and not (home / "topics" / "net" / "moves.jsonl").exists()


def test_move_refuses_when_a_marks_ledger_is_damaged(cfg, home, capsys):
    """A damaged marks.jsonl read as 'no mark', so move went ahead and the mark was lost."""
    from kenloop.core import marks as M
    topic(cfg, home, "net", ["a :: one :: x"])
    topic(cfg, home, "sec", ["c :: three :: z"])
    M.mark(cfg, "net", "a:one", "problem")
    with M._marks_path(cfg, "net").open("a") as f:
        f.write("{half\n")
    code, out = run(home, "move", "net", "a:one", "sec", capsys=capsys)
    assert code == 2 and "marks ledger is damaged" in out.err
    assert not (home / "topics" / "net" / "moves.jsonl").exists()


def test_doctor_names_the_topic_of_a_newer_row_and_lists_each(cfg, home, monkeypatch, capsys):
    """The finding said 'log.jsonl line 2' with no topic, and one topic's row hid
    another's at the same line."""
    import json
    _newer_middle(cfg, home, monkeypatch)
    (home / "topics" / "sec" / "log.jsonl").write_text(
        json.dumps({"date": "2030-01-01", "concept": "c:three", "correct": True, "result": "ok", "mode": "x"}) + "\n"
        + json.dumps({"date": "2030-01-01", "concept": "c:three", "correct": True, "result": "ok", "mode": "oral"}) + "\n")
    _, out = run(home, "doctor", capsys=capsys)
    assert "FINDING net/log.jsonl line 2" in out.out and "FINDING sec/log.jsonl line 2" in out.out


def test_a_newer_format_is_a_doctor_finding_and_a_stamp_it_cannot_read_is_kept(cfg, home, capsys):
    from kenloop.core import home as H
    topic(cfg, home, "net", ["a :: one :: x"])
    (home / H.FORMAT_FILE).write_text("7\n")
    _, out = run(home, "doctor", capsys=capsys)
    assert "FINDING this home was written by a newer ken" in out.out
    (home / H.FORMAT_FILE).write_text("2.0\n")
    run(home, "due", capsys=capsys)
    assert (home / H.FORMAT_FILE).read_text() == "2.0\n"


def test_the_assessment_says_how_many_newer_rows_it_left_out(cfg, home, monkeypatch, capsys):
    from kenloop import certs
    _newer_middle(cfg, home, monkeypatch)
    capsys.readouterr()
    certs.record_assessment(cfg, "net", "Vendor", ["a=50"])
    assert "1 log row(s) a newer ken wrote are not counted" in capsys.readouterr().out


def test_the_assessment_counts_a_right_guess_as_right_as_the_exam_would(cfg, home, monkeypatch, capsys):
    """The outside exam scores a right guess; the record's column does too
    (credit elsewhere still treats a guess as no credit)."""
    from kenloop import certs
    topic(cfg, home, "c", ["net :: Ports :: numbers"])
    for d in ("2030-01-01", "2030-01-02", "2030-01-03"):
        at(monkeypatch, d)
        L.record(cfg, "c", "net:ports", "ok", guess=True, quiet=True)
    capsys.readouterr()
    certs.record_assessment(cfg, "c", "Vendor", ["net=100"])
    assert "100% of 3" in capsys.readouterr().out


# ---- t. four found in use: a removed concept, a repeated empty close, lost log rows, the exam clamp ----

def test_a_holder_taken_out_of_its_syllabus_lends_nothing(cfg, home, monkeypatch):
    """A concept whose line was removed from syllabus.md kept its state and went on lending height
    through its links; it no longer stands for anything."""
    _lent_from_hi(cfg, home, monkeypatch)
    (home / "topics" / "hi" / "syllabus.md").write_text("## Concepts\n- a :: other :: y\n")
    n, _label, _why, _d = HT.height(cfg, "lo", "a:slice")
    assert n == 0
    from kenloop import links as K
    _found, problems = K.links(cfg)
    assert any("no longer in hi's syllabus.md" in p for p in problems)


def test_a_second_empty_close_the_same_day_is_refused(cfg, home, monkeypatch):
    """Closing twice with nothing to say wrote two empty journal rows for one sitting."""
    from kenloop import journal as J
    topic(cfg, home, "net", ["a :: subnetting :: cidr"])
    at(monkeypatch, "2030-01-01")
    L.record(cfg, "net", "a:subnetting", "ok", quiet=True)
    assert run(home, "close", "net")[0] == 0
    n = len(J.rows(cfg, "net"))
    assert run(home, "close", "net")[0] == 64
    assert len(J.rows(cfg, "net")) == n
    assert run(home, "close", "net", "--three", "one", "--three", "two", "--three", "three")[0] == 0   # content still goes in
    assert len(J.rows(cfg, "net")) == n + 1


def test_log_rows_removed_by_hand_are_a_doctor_finding_until_accepted(cfg, home, monkeypatch, capsys):
    """Removing log rows by hand and rebuilding left doctor clean: the history was gone without a trace."""
    from kenloop import loop
    topic(cfg, home, "net", ["a :: subnetting :: cidr", "a :: vlan :: tags"])
    for d, c in (("2030-01-01", "a:subnetting"), ("2030-01-02", "a:vlan"), ("2030-01-03", "a:subnetting")):
        at(monkeypatch, d)
        L.record(cfg, "net", c, "ok", quiet=True)
    p = home / "topics" / "net" / "log.jsonl"
    p.write_text("".join(p.read_text().splitlines(keepends=True)[:-1]))
    L.rebuild(cfg, "net")
    capsys.readouterr()
    assert loop.doctor(cfg) >= loop.DRIFT
    assert "1 row(s) fewer" in capsys.readouterr().out
    L.rebuild(cfg, "net", accept_shorter=True)
    capsys.readouterr()
    loop.doctor(cfg)
    assert "fewer than it once did" not in capsys.readouterr().out
