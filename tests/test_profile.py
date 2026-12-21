"""ken profile: the curated learner page a tutor reads first; notes since it was updated follow it."""
from kenloop import session as SS
from kenloop.core import learn as L

from conftest import run, session


def _notes(home, text):
    (home / "learner.md").write_text(text)


def test_scaffold_writes_once_and_profile_prints_it(cfg, home, capsys):
    run(home, "profile")
    assert "no profile yet" in capsys.readouterr().out
    assert run(home, "profile", "--scaffold")[0] == 0
    p = home / "profile.md"
    assert "\nUpdated:\n" in p.read_text() and "## How to teach them" in p.read_text()
    p.write_text("# Learner profile\n\nUpdated: 2030-03-01\n\n## Who\n\nSecurity.\n")
    run(home, "profile", "--scaffold")
    assert "Security." in p.read_text()
    capsys.readouterr()
    run(home, "profile")
    assert "Security." in capsys.readouterr().out


def test_session_shows_the_profile_then_only_newer_notes(cfg, home, capsys):
    L.plan(cfg, "t")
    _notes(home, "# Notes on the learner\n\n## 2030-02-01\n- old rule\n\n## 2030-03-10\n- new rule\n")
    (home / "profile.md").write_text("# Learner profile\n\nUpdated: 2030-03-01\n\n<!-- hide -->\n## Who\n\nSecurity.\n")
    d = session(home, capsys, "t")[1]
    assert d["profile"]["updated"] == "2030-03-01" and d["profile"]["lines"] == ["## Who", "Security."]
    assert d["learner_notes"] == ["2030-03-10: new rule"] and d["notes_in_profile"] == 1


def test_a_fresh_scaffold_hides_nothing_and_a_same_day_note_shows(cfg, home, capsys):
    L.plan(cfg, "t")
    _notes(home, "# Notes on the learner\n\n## 2030-02-01\n- old rule\n")
    run(home, "profile", "--scaffold")
    assert session(home, capsys, "t")[1]["learner_notes"] == ["2030-02-01: old rule"]   # empty template: all show
    (home / "profile.md").write_text("# Learner profile\n\nUpdated: 2030-03-20\n")
    _notes(home, "# Notes on the learner\n\n## 2030-02-01\n- old rule\n\n## 2030-03-20\n- same day rule\n")
    assert session(home, capsys, "t")[1]["learner_notes"] == ["2030-03-20: same day rule"]


def test_a_future_updated_day_is_flagged_and_hides_nothing(cfg, home, capsys):
    L.plan(cfg, "t")
    _notes(home, "# Notes on the learner\n\n## 2030-02-01\n- old rule\n")
    (home / "profile.md").write_text("# Learner profile\n\nUpdated: 2099-01-01\n")
    d = session(home, capsys, "t")[1]
    assert d["profile"]["future_day"] and d["learner_notes"] == ["2030-02-01: old rule"]


def test_without_a_profile_every_note_shows_and_without_a_day_none_are_hidden(cfg, home, capsys):
    L.plan(cfg, "t")
    _notes(home, "# Notes on the learner\n\n## 2030-02-01\n- old rule\n")
    d = session(home, capsys, "t")[1]
    assert d["profile"] is None and d["learner_notes"] == ["2030-02-01: old rule"]
    (home / "profile.md").write_text("# Learner profile\n\n## Who\n")
    d = session(home, capsys, "t")[1]
    assert d["profile"]["updated"] is None and d["learner_notes"] == ["2030-02-01: old rule"]
    assert SS.profile_updated(cfg) == ""


def test_a_directory_named_profile_is_not_read(cfg, home, capsys):
    (home / "profile.md").mkdir()
    assert SS.profile_updated(cfg) == ""
    run(home, "profile")
    assert "no profile yet" in capsys.readouterr().out
