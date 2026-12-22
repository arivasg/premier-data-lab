from datetime import datetime, timezone

import pytest

from ingest_fpl_teams_gameweeks import gameweek_rows, team_rows

NOW = datetime(2026, 12, 22, tzinfo=timezone.utc)


def make_teams(n=20):
    return [
        {"id": i + 1, "code": 100 + i, "name": f"Team {i}", "short_name": f"T{i}"}
        for i in range(n)
    ]


def make_events(n=38):
    return [
        {
            "id": i + 1,
            "name": f"Gameweek {i + 1}",
            "deadline_time": "2026-08-15T17:30:00Z",
            "finished": False,
            "data_checked": False,
        }
        for i in range(n)
    ]


def test_team_rows_happy_path():
    rows = team_rows(make_teams(), NOW)
    assert len(rows) == 20
    season, ingested_at, source, h, code, tid, payload = rows[0]
    assert source == "fpl_bootstrap_teams"
    assert (code, tid) == (100, 1)
    assert len(h) == 64  # sha256 hex


def test_team_rows_wrong_count():
    with pytest.raises(ValueError, match="expected 20 teams"):
        team_rows(make_teams(19), NOW)


def test_team_rows_duplicate_code():
    teams = make_teams()
    teams[1]["code"] = teams[0]["code"]
    with pytest.raises(ValueError, match="not unique"):
        team_rows(teams, NOW)


def test_team_rows_missing_key():
    teams = make_teams()
    del teams[0]["short_name"]
    with pytest.raises(ValueError, match="missing required keys"):
        team_rows(teams, NOW)


def test_gameweek_rows_happy_path():
    rows = gameweek_rows(make_events(), NOW)
    assert len(rows) == 38
    assert rows[0][2] == "fpl_bootstrap_events"


def test_gameweek_rows_wrong_count():
    with pytest.raises(ValueError, match="expected 38 gameweeks"):
        gameweek_rows(make_events(37), NOW)
