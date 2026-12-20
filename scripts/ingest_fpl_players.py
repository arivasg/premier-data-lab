"""Ingest FPL bootstrap players into bronze.fpl_players.

Append-only snapshot: one row per player per run, key columns plus
the untouched JSON record. Credentials come from environment
variables (same values as ~/.dbt/profiles.yml); never commit them.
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

TABLE = f"{CATALOG}.{SCHEMA}.fpl_players"
SOURCE_NAME = "fpl_bootstrap_elements"


def fetch_players() -> list[dict]:
    bootstrap = fetch("bootstrap-static/")
    players = bootstrap["elements"]
    if len(players) <= 500:
        raise ValueError(f"suspicious player count: {len(players)}")
    if not all("code" in p and "id" in p and "web_name" in p for p in players):
        raise ValueError("missing required keys in player records")
    codes = [p["code"] for p in players]
    if len(codes) != len(set(codes)):
        raise ValueError("player codes not unique")
    return players


def build_rows(players: list[dict], ingested_at: datetime) -> list[tuple]:
    rows = []
    for p in players:
        payload, payload_hash = payload_and_hash(p)
        rows.append((
            SEASON,
            ingested_at,
            SOURCE_NAME,
            payload_hash,
            p["code"],
            p["id"],
            payload,
        ))
    return rows


def main() -> None:
    db_config = get_databricks_config()

    players = fetch_players()
    ingested_at = datetime.now(timezone.utc)
    rows = build_rows(players, ingested_at)

    with connect_databricks(db_config) as conn:
        with conn.cursor() as cur:
            cur.execute(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA}")
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE} (
                    season STRING,
                    ingested_at TIMESTAMP,
                    source_name STRING,
                    payload_hash STRING,
                    player_code BIGINT,
                    player_id BIGINT,
                    payload STRING
                ) USING DELTA
            """)
            insert_batches(cur, TABLE, rows)

    print(f"inserted {len(rows)} rows into {TABLE} (ingested_at={ingested_at.isoformat()})")


if __name__ == "__main__":
    main()
