"""Ingest FPL bootstrap teams and gameweeks into Bronze.

Snapshot each run: team strength/form and gameweek
finished/data_checked flags change through the season.
Append-only hybrid-raw rows via _fpl_common.
"""

from datetime import datetime, timezone

from _fpl_common import (
    CATALOG,
    SCHEMA,
    SEASON,
    connect_databricks,
    fetch,
    get_databricks_config,
    insert_batches,
    payload_and_hash,
)

TEAMS_TABLE = f"{CATALOG}.{SCHEMA}.fpl_teams"
GAMEWEEKS_TABLE = f"{CATALOG}.{SCHEMA}.fpl_gameweeks"


def team_rows(teams: list[dict], ingested_at: datetime) -> list[tuple]:
    if len(teams) != 20:
        raise ValueError(f"expected 20 teams, got {len(teams)}")
    if not all(all(k in t for k in ("id", "code", "name", "short_name")) for t in teams):
        raise ValueError("missing required keys in team records")
    codes = [t["code"] for t in teams]
    if len(codes) != len(set(codes)):
        raise ValueError("team codes not unique")
    ids = [t["id"] for t in teams]
    if len(ids) != len(set(ids)):
        raise ValueError("team ids not unique")
    rows = []
    for t in teams:
        payload, h = payload_and_hash(t)
        rows.append((
            SEASON,
            ingested_at,
            "fpl_bootstrap_teams",
            h,
            t["code"],
            t["id"],
            payload,
        ))
    return rows


def gameweek_rows(events: list[dict], ingested_at: datetime) -> list[tuple]:
    if len(events) != 38:
        raise ValueError(f"expected 38 gameweeks, got {len(events)}")
    keys = ("id", "name", "deadline_time", "finished", "data_checked")
    if not all(all(k in e for k in keys) for e in events):
        raise ValueError("missing required keys in event records")
    ids = [e["id"] for e in events]
    if len(ids) != len(set(ids)):
        raise ValueError("gameweek ids not unique")
    rows = []
    for e in events:
        payload, h = payload_and_hash(e)
        rows.append((
            SEASON,
            ingested_at,
            "fpl_bootstrap_events",
            h,
            e["id"],
            payload,
        ))
    return rows


def main() -> None:
    db_config = get_databricks_config()

    bootstrap = fetch("bootstrap-static/")
    ingested_at = datetime.now(timezone.utc)
    teams = team_rows(bootstrap["teams"], ingested_at)
    gameweeks = gameweek_rows(bootstrap["events"], ingested_at)

    with connect_databricks(db_config) as conn:
        with conn.cursor() as cur:
            cur.execute(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA}")
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TEAMS_TABLE} (
                    season STRING,
                    ingested_at TIMESTAMP,
                    source_name STRING,
                    payload_hash STRING,
                    team_code BIGINT,
                    team_id BIGINT,
                    payload STRING
                ) USING DELTA
            """)
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {GAMEWEEKS_TABLE} (
                    season STRING,
                    ingested_at TIMESTAMP,
                    source_name STRING,
                    payload_hash STRING,
                    gameweek_id BIGINT,
                    payload STRING
                ) USING DELTA
            """)
            insert_batches(cur, TEAMS_TABLE, teams)
            insert_batches(cur, GAMEWEEKS_TABLE, gameweeks)

    print(
        f"inserted {len(teams)} rows into {TEAMS_TABLE} "
        f"(ingested_at={ingested_at.isoformat()})"
    )
    print(
        f"inserted {len(gameweeks)} rows into {GAMEWEEKS_TABLE} "
        f"(ingested_at={ingested_at.isoformat()})"
    )


if __name__ == "__main__":
    main()
