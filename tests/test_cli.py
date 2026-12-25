from __future__ import annotations

import json
from typing import Any

import pytest

from tennis_elo import collect
from tennis_elo.cli import main


def run(capsys: Any, *args: str) -> tuple[int, str, str]:
    code = main(list(args))
    got = capsys.readouterr()
    return code, got.out, got.err


def test_rates_whole_seasons_and_checks_the_last(server: Any, capsys: Any) -> None:
    code, out, _ = run(capsys, "--json", "--from", "2023", "--to", "2026", "--top", "5")
    d = json.loads(out)
    assert code == 0
    # Nine events over four seasons, one season not held, two results in each that say nothing.
    assert d["matches"] == 35 * 118 and d["left_out"] == 70
    # The strongest made-up players come out on top, in a table of the asked size.
    assert len(d["table"]) == 5 and {r["id"] for r in d["table"][:3]} <= {f"pl_{n}" for n in range(8)}
    c = d["check"]
    assert c["season"] == 2026 and 900 < c["matches"] <= 9 * 118
    assert 65 < c["higher_rated_won"] < 85 and set(c["by_surface"]) == {"hard", "clay", "grass"}
    assert c["ranked_matches"] < c["matches"]
    # What it said and what happened stay close.
    assert all(abs(b["said"] - b["won"]) < 12 for b in c["bands"] if b["matches"] > 80)
    assert all(q["limit"] == "50" for _, q in server.asked)


def test_the_table_is_for_people(server: Any, capsys: Any) -> None:
    code, out, _ = run(capsys, "--from", "2025", "--to", "2026", "--surface", "clay", "--top", "3")
    assert code == 0 and "Tennis Elo, men, 2025 to 2026" in out and "The higher rated player won" in out and "None" not in out
    code, out, _ = run(capsys, "--from", "2026", "--to", "2026", "--levels", "slam")
    assert code == 0 and "None" not in out


def test_yesterday_on_the_free_key(server: Any, capsys: Any) -> None:
    code, out, _ = run(capsys, "yesterday")
    assert code == 0 and "beat" in out and "The higher rated player won" in out
    assert {p for p, _ in server.asked} == {"/v1/elo", "/v1/results/yesterday"}


def test_a_free_key_is_told_what_it_can_do(server: Any, capsys: Any) -> None:
    server.fail = [(403, {"error": {"code": "upgrade_required", "message": "This needs the Archive plan."}}, {})]
    code, out, err = run(capsys)
    assert code == 1 and out == "" and "This needs the Archive plan." in err and "tennis-elo yesterday" in err


def test_waits_for_the_minute_and_not_for_the_day(server: Any, capsys: Any) -> None:
    server.fail = [(429, {"error": {"code": "rate_limited", "message": "Slow down."}}, {"Retry-After": "3"})]
    assert run(capsys, "yesterday")[0] == 0
    server.fail = [(429, {"error": {"code": "quota_exceeded", "message": "Used up."}}, {})]
    code, _, err = run(capsys, "yesterday")
    assert code == 1 and "Used up." in err


@pytest.mark.parametrize("args", [["--from", "2027", "--to", "2026"], ["--levels", "slam,club"], ["--levels", ""]])
def test_wrong_choices_stop_before_any_call(server: Any, capsys: Any, args: list[str]) -> None:
    assert run(capsys, *args)[0] == 1 and server.asked == []


def test_no_key(monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    monkeypatch.delenv("TENNIS_API_KEY", raising=False)
    code, _, err = run(capsys, "--json")
    assert code == 1 and "free key" in err


@pytest.mark.parametrize("change", [{"status": "walkover"}, {"status": None}, {"winner": None}, {"loser": {"id": None}}, {"loser": {"id": "pl_1"}}])
def test_results_that_say_nothing_are_left_out(change: dict[str, Any]) -> None:
    row = {"winner": {"id": "pl_1"}, "loser": {"id": "pl_2"}, "status": "completed", "date": "2026-01-01"}
    assert collect.match(row) and collect.match({**row, **change}) is None


def test_a_result_full_of_blanks() -> None:
    m = collect.match({"winner": {"id": "pl_1", "name": None}, "loser": {"id": "pl_2"}, "status": "completed", "tournament": None, "ranks": None, "start_time": None, "date": None})
    assert m and m.surface is None and m.winner_rank is None
