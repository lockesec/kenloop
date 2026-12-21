"""A number two machines both handed out before a merge is named, in every ledger that numbers its rows."""
import json

import pytest

from conftest import doctor, make_topic

SCOUT = {"id": 1, "date": "2030-03-19", "topic": "t", "concept": "d:c", "line": "d :: e :: x", "kind": "piece",
         "why": "w", "url": "", "after": 0}
ASK = {"event": "ask", "id": "q1", "date": "2030-03-19", "question": "why is ice slippery"}


@pytest.mark.parametrize("ledger,row,other", [("scouts.jsonl", SCOUT, {"line": "d :: f :: x"}),
                                              ("asks.jsonl", ASK, {"question": "why is glass clear"})])
def test_one_number_on_two_rows_is_a_finding(cfg, home, capsys, ledger, row, other):
    make_topic(cfg, home, "t", ["d :: c :: x"])
    named = f"{ledger}: id {row['id']} is on 2 rows"
    (home / ledger).write_text(json.dumps(row) + "\n")
    assert not any(named in i["text"] for i in doctor(home, capsys)[1]["items"])
    with (home / ledger).open("a") as f:
        f.write(json.dumps({**row, **other}) + "\n")
    code, d = doctor(home, capsys)
    assert code >= 1 and any(i["level"] == "FINDING" and named in i["text"] for i in d["items"])


def test_doctor_names_a_damaged_questions_ledger_once(cfg, home, capsys):
    make_topic(cfg, home, "t", ["d :: c :: x"])
    (home / "asks.jsonl").write_text("{broken\n")
    code, d = doctor(home, capsys)
    assert code == 2 and sum("asks.jsonl line 1" in i["text"] for i in d["items"]) == 1
