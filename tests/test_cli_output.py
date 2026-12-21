"""Command-line output: error prefixes, console encodings and what init says."""
import io

from kenloop import cli
from conftest import run


# --- Command-line output --------------------------------------------------------------------------

def test_a_legacy_console_does_not_crash_after_writing(home, monkeypatch):
    buf = io.BytesIO()
    monkeypatch.setattr("sys.stdout", io.TextIOWrapper(buf, encoding="cp1252"))
    cli.main(["--home", str(home), "jobs", "intake", "--company", "A", "--role", "B"])
    assert cli.main(["--home", str(home), "jobs", "status", "a-b", "applied"]) == 0


def test_init_names_the_facts_it_recreated(tmp_path, capsys):
    h = tmp_path / "h"
    assert cli.main(["--home", str(h), "init"]) == 0
    capsys.readouterr()
    assert cli.main(["--home", str(h), "init"]) == 0
    assert "recreated" not in capsys.readouterr().out
    (h / "facts.md").unlink()
    assert cli.main(["--home", str(h), "init"]) == 0
    out = capsys.readouterr().out
    assert "recreated facts.md" in out and (h / "facts.md").exists()


def test_error_prefixes_are_not_doubled(home, capsys):
    code, out = run(home, "--bogus-flag", capsys=capsys)
    assert code == 64 and "ken: ken" not in out.err
    code, out = run(home, "jobs", capsys=capsys)
    assert code == 64 and "ken: ken" not in out.err
    code, out = run(home, "jobs", "discover", "--board", "fixture", "--company", "nonexist", capsys=capsys)
    line = [x for x in out.out.splitlines() if x.startswith("ERROR")][0]
    assert line.count("fixture:nonexist") == 1


# --- The text views: wording pinned here once, from data; the other tests read --json ------------------

def _concept(cid, badge, scope="exam", **kw):
    return {"concept": cid, "scope": scope, "badge": badge, "correct": 1, "attempts": 2, "recurring": None,
            "last_miss": None, "breadth_untested": False, "same_day_repeats": 0, "asked_deeper": 0,
            "unbanked_credit": False, "recall": None, **kw}


def test_mastery_text():
    from kenloop.core import views as V
    d = {"topic": "web", "title": "Web", "exam_scope": 2, "depth_scope": 1,
         "counts": {"mastered": 1, "good": 0, "fair": 0, "weak": 1, "new": 0},
         "coverage": {"answered": 2, "total": 2, "domains": [
             {"domain": "http", "answered": 2, "total": 2, "unmeasured": False},
             {"domain": "tls", "answered": 0, "total": 0, "unmeasured": True}]},
         "concepts": [
             _concept("http:a", "mastered", breadth_untested=True, unbanked_credit=True,
                      recall={"pct": 40, "band": "faded"}, same_day_repeats=2, asked_deeper=1),
             _concept("http:b", "weak", recurring={"note": "thinks a body is required", "times": 2}),
             _concept("http:c", "weak", scope="depth", last_miss="mixes up SYN and ACK")],
         "calibration": {"high": {"right": 1, "stated": 1}},
         "reasoning": {"chain": {"mean": 2.0, "n": 1}, "predict": {"mean": 0.0, "n": 1}},
         "weakest_move": "predict",
         "by_type": {"recall": {"right": 1, "asked": 1}, "edge": {"right": 0, "asked": 1}},
         "blind_spot": "edge"}
    assert V.mastery_lines(d) == [
        "Web: 1/2 mastered   mastered 1  good 0  fair 0  weak 1  new 0   (+1 depth-scope concept(s), listed apart, not counted)",
        "  exam coverage: 2/2 exam-scope concept(s) have any recorded answer",
        "    http                     2/2",
        "    tls                      0/0  UNMEASURED",
        "  mastered http:a                                   1/2  (breadth not tested)  "
        "(2 same-day repeat(s): counted, no credit)"
        "  (1 answer(s) asked deeper than the line's depth setting: the tutor's call)"
        "  (no banked question: the credit rests on answers graded off the record)  recall now 40% (faded): re-check it",
        "  weak     http:b                                   1/2  recurring x2: thinks a body is required",
        "  depth    http:c                                   1/2  (weak)  last miss: mixes up SYN and ACK",
        "",
        "  calibration (stated vs right): high 1/1; detail: `ken calibration web`",
        "  reasoning (dialogues, mean of 2): chain 2.0 (n=1)  predict 0.0 (n=1); weakest: predict",
        "  by question type: recall 1/1  edge 0/1; blind spot: edge",
    ]


def test_board_text():
    from kenloop.core import views as V
    row = {"topic": "web", "outlets": [], "mastered": 1, "exam_scope": 4, "pct": 25, "due": 2,
           "counts": {"mastered": 1, "good": 0, "fair": 1, "weak": 2, "new": 0},
           "reasoning": {"mean": 1.5, "n": 2}, "depth_scope": 1, "faded": 3, "passed": "2030-03-01"}
    plain = {**row, "topic": "net", "outlets": ["career", "exam"], "reasoning": None, "depth_scope": 0,
             "faded": 0, "passed": None}
    d = {"topics": [row, plain], "damaged": [{"topic": "gone", "reason": "concepts.json is not JSON"}],
         "code": 2}
    assert V.board_lines(d) == [
        "TOPIC                   OUTLETS       MASTERED      DUE   BADGES",
        "web                     curiosity     1/4 (25%)     2     mastered 1 good 0 fair 1 weak 2 new 0"
        "  reasoning 1.5/2 on 2  +1 depth  faded 3 (re-check)  [passed 2030-03-01: off the schedule]",
        "net                     career,exam   1/4 (25%)     2     mastered 1 good 0 fair 1 weak 2 new 0",
        "NOT EVALUABLE gone: concepts.json is not JSON",
    ]
    assert V.board_lines({"topics": [], "damaged": [], "code": 0}) == ["no topics yet; `ken plan SLUG` starts one"]


def test_due_text():
    from kenloop.core import reviews as R
    rows = [{"concept": "d:a", "due": "2030-01-01", "days_late": 60, "badge": "weak", "suspect": None,
             "reteach": {"date": "2030-01-01", "piece": None}},
            {"concept": "d:b", "due": "2030-03-01", "days_late": 3, "badge": "fair",
             "suspect": {"piece": "d:c", "date": "2030-02-28"}, "reteach": {"date": "2030-02-27", "piece": "the why"}},
            {"concept": "d:c", "due": None, "days_late": None, "badge": "new", "suspect": None, "reteach": None}]
    d = {"empty_home": False, "off_schedule": [{"topic": "sec", "passed": "2030-01-05"}],
         "topics": [{"topic": "t", "due": 4, "minutes": 8, "rows": rows, "held_back": 1},
                    {"topic": "u", "due": 0, "minutes": 0, "rows": [], "held_back": 0}], "limit": 3, "code": 0}
    assert R.due_lines(d) == [
        "sec: complete (exam passed 2030-01-05), off the schedule; `ken due sec` still reviews it",
        "t: 4 due (~8 min)",
        "  d:a  due 2030-01-01 (2 month(s) late)  [weak]  RE-TEACH FIRST: missed 2030-01-01; teach it "
        "(`ken taught t d:a`), and its cold recall is due the day after",
        "  d:b  due 2030-03-01 (3 day(s) late)  [fair]  suspect: its piece d:c was answered wrong on 2030-02-28"
        "  RE-TEACH FIRST: partial on 2030-02-27, missing: the why; teach that piece (`ken taught t d:b`), "
        "and its cold recall is due the day after",
        "  d:c  due unscheduled  [new]",
        "  … 1 more held back by --limit 3",
        "u: 0 due",
    ]
    assert R.due_lines({"empty_home": True, "off_schedule": [], "topics": [], "limit": 20, "code": 2}, "/h") == [
        "NOT EVALUABLE nothing to review: 0 topic(s) in /h; an empty home has no reviews due, "
        "which is not the same as none being due"]


def test_doctor_text():
    from kenloop import loop
    items = [{"level": "fixed", "kind": "gitattributes-fixed", "text": "added 1 ledger line(s) to .gitattributes: x"},
             {"level": "hint", "kind": "facts-wrap", "text": "facts.md line 3: wraps", "line": 3},
             {"level": "FINDING", "kind": "facts-struck", "text": "facts.md line 4: struck", "line": 4},
             {"level": "DRIFT", "kind": "drift", "text": "t: 1 concept(s)", "topic": "t", "concepts": 1}]
    d = {"items": items, "checked": {"roles": 2, "topics": 1}, "verdict": "DRIFT", "code": 3}
    assert loop.doctor_lines(d) == [
        "fixed: added 1 ledger line(s) to .gitattributes: x",
        "hint: facts.md line 3: wraps",
        "FINDING facts.md line 4: struck",
        "DRIFT t: 1 concept(s)",
        "checked 2 role(s) with a posting, 1 topic(s)",
        "DRIFT",
    ]
    assert loop.doctor_lines({**d, "items": [], "checked": {"roles": None, "topics": 1}, "verdict": "CLEAN"}) == [
        "checked 1 topic(s)", "CLEAN"]
    empty = {"level": "NOT EVALUABLE", "kind": "empty-home", "text": "nothing to check"}
    assert loop.doctor_lines({"items": [empty], "checked": None, "verdict": "NOT EVALUABLE", "code": 2}) == [
        "NOT EVALUABLE nothing to check"]


def test_session_text():
    from kenloop import session as SS
    d = {"topic": "t", "title": "Tea", "lane": "interest", "complete": "2030-03-01", "keep_studying": True,
         "intent": "pass", "depth": None, "intent_differs": 2, "exam_drift": ["d:a", "d:b"],
         "focus": {"focus": "u", "outside": True},
         "scale": {"rungs": ["ground", "walls", "roof"], "start": 0, "chosen": False, "climbing": 1, "empty_rungs": [2]},
         "trail": [{"topic": "t", "concept": "d:a"}, {"topic": "u", "concept": "d:z"}], "trail_damaged": None,
         "marks_damaged": ["marks.jsonl line 2: not JSON"], "marked_problems": ["d:b"], "offers_damaged": [],
         "placement_damaged_rows": 1,
         "onramp": {"argv": ["ken", "teach", "t", "d:a"], "why": "first untaught"},
         "in_play": {"ideas": [{"concept": "d:a", "height": 1, "label": "recalled", "why": "one cold recall", "depth": "exam",
                                "rests_on": [{"concept": "d:g", "height": 2, "label": "explained"}]},
                               {"concept": "d:b", "height": 0, "label": "new", "why": "never asked", "depth": "exam",
                                "rests_on": []}],
                     "wide_first": ["d:w"], "taught_today": [{"concept": "d:b", "first_recall": "2030-03-21"}],
                     "mode": {"name": "recall, then teach the gap", "concept": "d:a", "height": 1, "label": "recalled",
                              "depth": "exam", "intent": "pass", "how": "cold recall", "pull_up_first": ["d:g"]}},
         "taught": {"count": 3, "last": "d:b", "date": "2030-03-20"},
         "tutor_notes": ["2030-03-19: lead with a picture"],
         "tutor_gaps": {"damaged_rows": 0, "total": 4, "last": [{"date": "2030-03-18", "kind": "process", "gap": "too fast",
                                                            "by": "learner"}]},
         "proposals": "proposed starts (all topics): 1 of 2 agreed",
         "profile": {"updated": "2030-03-01", "future_day": False, "line_count": 2, "lines": ["## Who", "Security."]},
         "learner_notes": ["2030-03-10: new rule"], "notes_in_profile": 1,
         "open_questions": ["why salt?", "why pepper?"], "branches_reached": [{"source": "scout", "gap": "hashing"}],
         "next": {"argv": ["ken", "due", "t"], "reason": "1 due"}, "code": 0}
    assert SS.session_lines(d) == [
        'session: Tea (t), interest lane, complete (passed 2030-03-01), still studied',
        '  intent: pass (2 concept(s) differ, by line or rung); depth: not set',
        '  exam readiness NOT MEASURED: 2 exam-scope concept(s) set to understand/mechanism (e.g. d:a);'
        ' recalls there grade depth the exam does not ask. Split: mark the depth on-ramps `::'
        ' scope:depth` (or `ken move` them to their own topic) and set the exam lines intent pass,'
        ' depth exam (`ken settings t --intent pass --depth exam`)',
        '  focus: u (this session is outside it; `ken focus t` to pivot here)',
        '  scale: 3 rungs; start 0 (from placement); climbing rung 1 (walls)',
        '  1 of 3 rung(s) have no concepts yet (2 roof): add a line under ## Concepts in syllabus.md,'
        ' then `ken sync t`, before placing or teaching there',
        '  DAMAGED placement: 1 row(s) not read; the start above was placed without them (`ken doctor`)',
        '  trail: t/d:a > u/d:z; return with `ken trail --back`',
        '  DAMAGED marks.jsonl line 2: not JSON; marks are ignored until it is fixed',
        '  you marked as a problem: d:b',
        '  on-ramp: ken teach t d:a  (first untaught)',
        '  ideas in play (height: 0 new, 1 heard, 2 held, 3 carried):',
        '    d:a: 1 recalled at exam (one cold recall); rests on d:g (2 explained)',
        '    d:b: 0 new at exam (never asked)',
        '  wide first: no overview recorded for d:w; give the whole shape before its pieces (`ken'
        ' taught t CONCEPT --overview`)',
        '  taught today: d:b; first cold recall 2030-03-21 (a quiz on it today is a repeat, no credit)',
        '  mode: recall, then teach the gap, d:a at height 1 (recalled), depth exam, intent pass;'
        ' foundations to pull up from them first: d:g\n    how: cold recall',
        '  taught so far: 3 concept(s); last d:b on 2030-03-20',
        '  tutor notes: ',
        '    2030-03-19: lead with a picture',
        '  tutor gaps here: 4; the last 1 (do not repeat them):',
        "    2030-03-18 process: too fast (the learner's words)",
        '  proposed starts (all topics): 1 of 2 agreed',
        '  learner profile (updated 2030-03-01):',
        '    ## Who',
        '    Security.',
        '  learner notes since the profile: 1 (fold them in); 1 older one(s) are in the profile',
        '    2030-03-10: new rule',
        '  open questions: 2; latest: why pepper?',
        '  predicted branches reached (1): offer when the gap shows',
        '    scout hashing',
        '  next here: ken due t  (1 due)',
        '  record: taught -> `ken taught t CONCEPT`; a graded dialogue -> `ken talk t CONCEPT'
        ' --protocol`; a note on how this learner learns -> `ken note t "..."`',
    ]
    brief = {**d, "profile": {**d["profile"], "lines": None}, "in_play": {**d["in_play"], "mode": None}}
    got = SS.session_lines(brief)
    assert "  learner profile (updated 2030-03-01): 2 line(s), not shown (--brief); `ken profile` prints it" in got
    assert "  mode: nothing else in play here today; stop, or teach the next idea on the scale" in got
    bare = {**d, "profile": None, "notes_in_profile": 0, "tutor_notes": [], "trail": [], "trail_damaged": "trail.jsonl: torn"}
    got = SS.session_lines(bare)
    assert "  learner notes: (no profile yet: `ken profile --scaffold`)" in got and "  tutor notes: none yet" in got
    assert "  DAMAGED trail.jsonl: torn" in got
    future = {**d, "profile": {**d["profile"], "updated": "2099-01-01", "future_day": True}}
    assert SS.session_lines(future)[23:25] == [
        "  learner profile: Updated 2099-01-01 is later than today; read as no day, so every note shows",
        "  learner profile (updated on no stated day):"]


def test_jobs_gaps_text():
    from kenloop.career import seed as SD
    d = {"source": "upskill.json", "stale": False, "roles": 2, "buckets": [
            {"name": "Web security", "demand": 2.5, "planned": False, "items": [
                {"term": f"t{i}", "demand": 1.0, "count": 1, "noise": i == 0} for i in range(7)]},
            {"name": "Cloud", "demand": 1.25, "planned": True, "items": []}],
         "suggest": {"bucket": "Web security", "argv": ["ken", "plan", "web-security", "--from-gap", "Web security"]},
         "code": 0}
    assert SD.gaps_lines(d) == [
        "gaps: 2 demand bucket(s) from 2 role(s)",
        "   2.50  Web security  ",
        "           t0 (1.0, 1 role(s)) ignored",
        *[f"           t{i} (1.0, 1 role(s))" for i in range(1, 6)],
        "   1.25  Cloud  planned",
        f'suggest: {SD.H.PROG} plan web-security --from-gap "Web security"']
    assert SD.gaps_lines({**d, "roles": 0, "buckets": [], "suggest": None, "code": 2}) == [
        "NOT EVALUABLE gaps: 0 role(s) analysed in upskill.json, so no demand has been measured; "
        f"check a role (`{SD.H.PROG} jobs check SLUG`) and re-run `{SD.H.PROG} jobs upskill`"]


def test_jobs_wants_text():
    from kenloop.career import jobs as J
    d = {"configured": True, "roles": 4, "filters": [{"filter": "pay", "pass": 2, "fail": 1, "unknown": 1}],
         "set_aside": [{"slug": "acme-x", "verdict": "exclude", "why": "pay: no pay range stated"}], "damaged": [], "code": 0}
    assert J.wants_lines(d) == ["pay: 2 pass · 1 fail · 1 unknown of 4 role(s)",
                                "  EXCLUDE  acme-x: pay: no pay range stated"]
    assert J.wants_lines({**d, "configured": False}) == [
        'NOT EVALUABLE wants: no [wants] in config.toml (e.g. workplace = ["remote"], pay_min = 120000)']


def test_links_text():
    from kenloop import links as LK
    d = {"topic": None, "pending": False, "links": [
            {"a": "hi/a:whole", "rel": "contains", "b": "lo/a:slice", "written": {"a": "hi/a:old", "b": "lo/a:slice"},
             "confirmed": True, "proposed_by": "learner", "date": "2030-03-01", "confirmed_on": None, "why": "w" * 90},
            {"a": "al/d:one", "rel": "related", "b": "be/d:two", "written": None,
             "confirmed": False, "proposed_by": "tutor", "date": "2030-03-02", "confirmed_on": None, "why": "peers"}],
         "confirmed": 1, "proposed": 1, "problems": ["x contains y: not a concept there"], "code": 2}
    assert LK.show_lines(d) == [
        "  hi/a:whole contains lo/a:slice (written hi/a:old / lo/a:slice) [confirmed] " + "w" * 80,
        "  al/d:one related be/d:two [proposed by tutor] peers",
        "1 confirmed, 1 proposed (a proposal counts for nothing until confirmed)",
        "NOT EVALUABLE: x contains y: not a concept there"]
    assert LK.show_lines({"topic": "lo", "pending": True, "links": [], "confirmed": 0, "proposed": 0,
                          "problems": [], "code": 0}) == [
        f"links: none pending on lo; `{LK.H.PROG} link A B --why ...` records one"]


def test_lens_text():
    from kenloop import links as LK
    d = {"topic": "lo", "lines": [
            {"concept": "a:slice", "name": "slice", "depth": "exam", "status": "covered", "band": "fresh",
             "here": {"height": 0, "label": "new", "band": "", "text": ""},
             "covered": {"from": "hi/a:whole", "height": 2, "label": "held", "band": "fresh", "text": "96% now"},
             "parts_held": [], "peers": [{"rel": "after", "topic": "al", "concept": "d:two"}], "action": None},
            {"concept": "a:part", "name": "part", "depth": "mechanism", "status": "partial", "band": "faded",
             "here": {"height": 1, "label": "heard", "band": "missed", "text": "missed 2030-03-02"},
             "covered": None,
             "parts_held": [{"topic": "base", "concept": "b:x", "height": 3, "label": "carried", "depth": "exam",
                             "band": "faded", "text": "60% now", "passed": "2030-01-01"}],
             "peers": [], "action": "re-check"},
            {"concept": "a:own", "name": "own", "depth": "exam", "status": "held here", "band": "fading",
             "here": {"height": 2, "label": "held", "band": "fading", "text": "80% now"},
             "covered": None, "parts_held": [], "peers": [], "action": None}],
         "counts": {"held here": 1, "covered": 1, "partial": 1, "not held": 0}, "linked": 2,
         "borrowed": {"fresh": 1, "faded": 1}, "problems": ["hi: log damaged"], "code": 2}
    assert LK.lens_lines(d) == [
        '  [covered, fresh] slice (exam): here new; covered from hi/a:whole (held at exam; 96% now;'
        ' still asked here); after al/d:two (shown only)',
        '  [partial, faded] part (mechanism): here heard (missed 2030-03-02); base part held (carried'
        ' at exam; 60% now; base passed 2030-01-01); the rest UNMEASURED at mechanism; re-check it first',
        '  [held here, fading] own (exam): here held (80% now)',
        'lo: 3 line(s): 1 held here, 1 covered through a link (shown only, still asked), 1 a lower'
        ' slice held (the rest UNMEASURED), 0 not held yet',
        '  links found so far: 2 line(s) of 3 linked to another topic. A map from use, never complete:'
        ' an unlinked line says nothing about what you know from elsewhere (the first question finds out)',
        '  key: heard = taught or answered with help; held = an unaided answer is holding; carried ='
        ' two or more in a row over a week. (exam) is the question depth. fresh / fading / faded ='
        ' predicted recall 90%+ / 70-90% / under 70%; missed = the last answer was wrong; UNMEASURED ='
        ' nothing to read',
        '  borrowed evidence now: 1 fresh, 1 faded (predicted recall, default scheduler parameters: a'
        ' prediction, not a measurement)',
        'NOT EVALUABLE: hi: log damaged',
    ]


def test_gaps_text():
    from kenloop import gaps as G
    d = {"topic": None, "taught": 3, "damaged_rows": 1, "total": 3,
         "concepts": [{"topic": "t", "concept": "d:a", "gaps": [
                          {"date": "2030-03-01", "kind": "step", "gap": "skipped", "by": "tutor"},
                          {"date": "2030-03-02", "kind": "order", "gap": "formula first", "by": "tutor"}]},
                      {"topic": "t", "concept": "-", "gaps": [
                          {"date": "2030-03-02", "kind": "step", "gap": "too fast", "by": "learner"}]}],
         "kinds": [{"kind": "step", "n": 2}, {"kind": "order", "n": 1}],
         "untaught": 1, "about_session": 1, "by_learner": 1, "code": 2}
    assert G.show_lines(d) == [
        "t d:a: 2 gap(s)",
        "  2030-03-01 step: skipped",
        "  2030-03-02 order: formula first",
        "t (the session): 1 gap(s)",
        "  2030-03-02 step: too fast (the learner's words)",
        "tutor gaps: 3 on 1 concept(s), 3 concept(s) taught (1 gap(s) on concepts not marked taught); 1 about a "
        "session; 1 raised by the learner, 2 found by the tutor; by kind: step 2, order 1; 1 damaged line(s) not "
        "read, see `ken doctor`",
    ]
    assert G.show_lines({**d, "topic": "t", "total": 0, "damaged_rows": 0}) == [
        "no tutor gaps recorded in t over 3 taught concept(s)"]


def test_check_claims_text():
    from kenloop.career import jobs as J
    d = {"resume": "acme", "named_by_role": {"role": "acme", "resume": "tailored/acme.md"},
         "violations": [{"term": "Docker", "kind": "not held", "evidence": "not under ## Held: - Docker"}],
         "sheet": [{"line": 3, "text": "- Learning Kubernetes", "why": "qualifier 'Learning'"}],
         "unclosed": [{"what": "<!-- comment", "line": 4}], "checked": 2, "packs": ["web"], "acronyms": False,
         "code": 1}
    assert J.check_claims_lines(d) == [
        "resume: tailored/acme.md (named by role acme)",
        "VIOLATION not held     Docker: not under ## Held: - Docker",
        "SHEET CONTRADICTION facts.md line 3: - Learning Kubernetes (under ## Held but qualifier 'Learning'; "
        "not held)",
        "NOTE facts.md: the <!-- comment opened on line 4 never closes, so everything after it is hidden and "
        "counts as not held",
        "checked 2 resume term(s): 1 violation(s); 1 sheet contradiction(s) elsewhere in facts.md",
        "scope: lexicon terms only (web); a skill outside the packs is not checked; --acronyms adds acronyms "
        "and names",
    ]
    assert J.check_claims_lines({**d, "named_by_role": None, "packs": [], "acronyms": True})[-1] == \
        "scope: lexicon terms (no packs) plus acronyms and names"
