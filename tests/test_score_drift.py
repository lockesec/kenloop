"""A fit score pins the posting text it was scored on; when the stored text or the board's
posting moves afterwards, rank / show / brief / build say RE-SCORE instead of trusting it.
Regression for 2026-11-20: a role scored 4.7 was rewritten on the board (new title, AWS and data
science required), its stored text replaced by hand, and it was built and sent on the old score."""
import json

from kenloop.career import jobs as J


def meta(home, slug):
    return json.loads((home / "roles" / slug / "meta.json").read_text())


def put_meta(home, slug, m):
    (home / "roles" / slug / "meta.json").write_text(json.dumps(m))


def test_a_score_pins_the_posting_and_an_unchanged_posting_does_not_drift(cfg, home):
    slug, _ = J.intake(cfg, "Acme", "Analyst", jd="Vulnerability Management Analyst\nTenable, CVSS\n")
    J.score(cfg, slug, 4.5)
    m = meta(home, slug)
    assert m["scored_jd_sha"] and m["scored_on"]
    assert J.score_drift(cfg, slug, m) == ([], None)


def test_respacing_the_stored_text_is_not_a_change(cfg, home):
    slug, _ = J.intake(cfg, "Acme", "Analyst", jd="Analyst\nTenable, CVSS\n")
    J.score(cfg, slug, 4.5)
    (home / "roles" / slug / "jd.txt").write_text("Analyst  \r\n\r\n  Tenable,   CVSS\n")
    assert J.score_drift(cfg, slug, meta(home, slug))[0] == []


def test_replacing_the_stored_text_after_the_score_is_drift(cfg, home):
    slug, _ = J.intake(cfg, "Acme", "Analyst", jd="Vulnerability Management Analyst\nTenable\n")
    J.score(cfg, slug, 4.7)
    (home / "roles" / slug / "jd.txt").write_text("Threat Exposure Analyst\nAWS required, pandas\n")
    reasons, _ = J.score_drift(cfg, slug, meta(home, slug))
    assert reasons and "not the text scored" in reasons[0]


def test_a_force_refresh_with_new_text_is_drift_until_rescored(cfg, home):
    slug, _ = J.intake(cfg, "Acme", "Analyst", jd="old text\n")
    J.score(cfg, slug, 4.5)
    J.intake(cfg, "Acme", "Analyst", jd="new text\n", slug=slug, force=True)
    assert J.score_drift(cfg, slug, meta(home, slug))[0]
    J.score(cfg, slug, 4.0)                                       # re-scoring re-pins
    assert J.score_drift(cfg, slug, meta(home, slug)) == ([], None)


def test_a_board_change_after_the_score_is_drift_one_before_is_not(cfg, home):
    slug, _ = J.intake(cfg, "Acme", "Analyst", jd="text\n")
    J.score(cfg, slug, 4.5)
    m = meta(home, slug)
    m["board_changed"] = m["scored_on"]
    put_meta(home, slug, m)
    assert "board reported" in J.score_drift(cfg, slug, meta(home, slug))[0][0]
    m["board_changed"] = "2000-01-01"
    put_meta(home, slug, m)
    assert J.score_drift(cfg, slug, meta(home, slug))[0] == []


def test_a_score_older_than_the_pin_is_not_evaluable_never_clean(cfg, home):
    slug, _ = J.intake(cfg, "Acme", "Analyst", jd="text\n")
    J.score(cfg, slug, 4.5)
    m = meta(home, slug)
    m.pop("scored_jd_sha")
    m.pop("scored_on")
    put_meta(home, slug, m)
    reasons, unpinned = J.score_drift(cfg, slug, meta(home, slug))
    assert reasons == [] and unpinned and "cannot be told" in unpinned


def test_an_unscored_role_has_nothing_to_drift(cfg, home):
    slug, _ = J.intake(cfg, "Acme", "Analyst", jd="text\n")
    assert J.score_drift(cfg, slug, meta(home, slug)) == ([], None)


def test_rank_show_and_brief_surface_a_stale_score(cfg, home, capsys):
    slug, _ = J.intake(cfg, "Acme", "Analyst", jd="Analyst\nTenable\n")
    J.score(cfg, slug, 4.5)
    (home / "roles" / slug / "jd.txt").write_text("Different job\nAWS\n")
    J.rank(cfg)
    J.show(cfg, slug)
    out = capsys.readouterr().out
    assert "## Re-score first: the posting moved under the score (1)" in out
    assert f"  {slug}  " in out and "RESCORE" in out
