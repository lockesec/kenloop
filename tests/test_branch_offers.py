"""The tool's branch offers: what in the record raises one, how its key stays stable, and that a
damaged record never reads as "nothing to offer". Each rule has a negative control beside it."""
from kenloop import loop
from kenloop.core import branches as B
from kenloop.core import learn as L
from kenloop.core import onramp as O
from kenloop.core.errors import NOT_EVALUABLE, OK

import pytest

SYL = ("# T\n\n## Concepts\n- m :: Models :: how models work\n- s :: TLS :: transport security\n"
       "- d :: SQL :: queries\n- r :: L2 :: weight penalty\n- v :: SVD :: matrix factorisation\n"
       "- la :: Dot :: inner product\n- c :: The cost of training :: compute\n")
M = "m:models"
RUBRIC = {"chain": 1, "predict": 1, "limits": 1}


@pytest.fixture
def t(cfg, home):
    L.plan(cfg, "t")
    (home / "topics" / "t" / "syllabus.md").write_text(SYL)
    L.sync(cfg, "t", quiet=True)
    return cfg


def _talk(cfg, **belief):
    L.record(cfg, "t", M, "partial", mode="dialogue", rubric=RUBRIC, grader="g",
             belief={"before": "b", "after": "a", **belief}, quiet=True)


def _srcs(cfg):
    offers, problems = B.candidates(cfg, "t")
    assert problems == []
    return [c["source"] for c in offers]


# --- 2. short technical words name a concept ---------------------------------------------------

@pytest.mark.parametrize("text", ["the TLS handshake", "SQL joins", "an L2 penalty", "SVD of a matrix",
                                  "the dot product"])
def test_short_technical_names_are_on_the_syllabus(t, text):
    assert B._on_syllabus(L.load_state(t, "t")["concepts"], text)


@pytest.mark.parametrize("text", ["what is the cost of it", "how to do it in 2030", "42 of them"])
def test_function_words_and_bare_numbers_name_nothing(t, text):
    # control: "the", "of", "is" and numbers are words now too short to have been seen before
    assert not B._on_syllabus(L.load_state(t, "t")["concepts"], text)
    assert not ({"2030", "42"} & B._words(text))


# --- 3. two records of one kind on one day keep their own keys --------------------------------

def test_two_dialogues_on_one_day_are_two_offers_decided_apart(t):
    _talk(t, broke="first widget gizmo")
    _talk(t, broke="second thingamajig")
    first, second = _srcs(t)
    assert first == f"dialogue:2030-03-20:{M}:broke" and second == f"dialogue:2030-03-20:{M}#2:broke"
    O.branch(t, "t", M, by="tool", source=first, note="later")
    assert _srcs(t) == [second]


def test_a_bare_key_decided_before_the_suffix_still_closes_the_first_dialogue_only(t):
    _talk(t, broke="first widget gizmo")
    O.branch(t, "t", M, by="tool", source=f"dialogue:2030-03-20:{M}:broke", note="old row")
    _talk(t, broke="second thingamajig")
    assert _srcs(t) == [f"dialogue:2030-03-20:{M}#2:broke"]


def test_a_gap_moved_onto_the_syllabus_does_not_shift_a_later_key(t, home):
    _talk(t, broke="first widget gizmo")
    _talk(t, broke="second thingamajig")
    (home / "topics" / "t" / "syllabus.md").write_text(SYL + "- m :: Widget gizmo :: the first gap\n")
    L.sync(t, "t", quiet=True)
    assert _srcs(t) == [f"dialogue:2030-03-20:{M}#2:broke"]


# --- 1. offers from quiz records, not only dialogues ------------------------------------------

def test_a_partial_lacking_an_off_syllabus_piece_is_offered(t):
    L.record(t, "t", M, "partial", piece="attention heads", quiet=True)
    assert _srcs(t) == [f"piece:2030-03-20:{M}"]


def test_a_partial_lacking_a_piece_already_on_the_syllabus_is_not(t):
    L.record(t, "t", M, "partial", piece="the TLS part", quiet=True)
    assert _srcs(t) == []


def test_the_same_error_type_twice_is_offered_once(t):
    for note in ("mixed models with agents", "mixed them again"):
        L.record(t, "t", M, "miss", note=note, etype="concept-conflation", quiet=True)
    offers, _ = B.candidates(t, "t")
    assert [c["source"] for c in offers] == [f"etype:{M}:concept-conflation"]
    assert "2 open concept-conflation errors" in offers[0]["gap"]


@pytest.mark.parametrize("etypes", [("concept-conflation",), ("concept-conflation", "detail-slip"),
                                    ("other", "other")])
def test_one_miss_or_two_different_error_types_offer_nothing(t, etypes):
    # control: one cold miss is re-taught, not branched; two kinds, or two catch-alls, are no pattern
    for et in etypes:
        L.record(t, "t", M, "miss", note=f"a {et}", etype=et, quiet=True)
    assert _srcs(t) == []


def test_an_error_type_offer_is_one_shot_once_decided(t):
    for i in range(2):
        L.record(t, "t", M, "miss", note=f"slip {i}", etype="concept-conflation", quiet=True)
    O.branch(t, "t", M, by="tool", source=f"etype:{M}:concept-conflation", decline="just careless")
    L.record(t, "t", M, "miss", note="slip 3", etype="concept-conflation", quiet=True)
    assert _srcs(t) == []


# --- 4. a damaged record is NOT EVALUABLE, never "no offers" ----------------------------------

@pytest.mark.parametrize("name", ["log.jsonl", "placement.jsonl"])
def test_a_damaged_record_is_reported_not_read_as_no_offers(t, home, capsys, name):
    with (home / "topics" / "t" / name).open("a") as f:
        f.write("{not json\n")
    offers, problems = B.candidates(t, "t")
    assert offers == [] and problems and problems[0].startswith(name)
    capsys.readouterr()
    assert B.report(t, "t") == NOT_EVALUABLE
    out = capsys.readouterr().out
    assert "no open offers" not in out and "NOT EVALUABLE" in out and name in out


def test_a_clean_record_reports_ok(t, capsys):
    # control: the same report on an undamaged record
    assert B.report(t, "t") == OK
    assert "the tool has no open offers" in capsys.readouterr().out


def test_the_next_line_says_a_damaged_count_is_a_floor():
    assert "at least 0 branch offer(s)" in loop._offers_note(0, ["t"])
    assert "NOT EVALUABLE in t" in loop._offers_note(3, ["t"])
    assert loop._offers_note(0, []) == "" and "NOT" not in loop._offers_note(2, [])
