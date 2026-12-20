"""Ingest FPL bootstrap players into bronze.fpl_players.

Append-only snapshot: one row per player per run, key columns plus
the untouched JSON record. Credentials come from environment
variables (same values as ~/.dbt/profiles.yml); never commit them.
"""

import hashlib
import json
import os
import urllib.request
from datetime import datetime, timezone

from databricks import sql

SEASON = os.environ.get("FPL_SEASON", "2026-27")
CATALOG = os.environ.get("DATABRICKS_CATALOG", "workspace")
SCHEMA = "bronze"
TABLE = f"{CATALOG}.{SCHEMA}.fpl_players"
SOURCE_NAME = "fpl_bootstrap_elements"
URL = "https://fantasy.premierleague.com/api/bootstrap-static/"
BATCH_SIZE = 100


def fetch_players() -> list[dict]:
    req = urllib.request.Request(
        URL, headers={"User-Agent": "premier-data-lab/0.1 (personal project)"}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        bootstrap = json.loads(resp.read().decode("utf-8"))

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
        payload = json.dumps(p, sort_keys=True, ensure_ascii=False)
        payload_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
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


def insert_batches(cur, table: str, rows: list[tuple], batch_size: int = BATCH_SIZE) -> None:
    row_placeholder = "(?, ?, ?, ?, ?, ?, ?)"
    for i in range(0, len(rows), batch_size):
        batch = rows[i : i + batch_size]
        placeholders = ", ".join([row_placeholder] * len(batch))
        params = [value for row in batch for value in row]
        cur.execute(f"INSERT INTO {table} VALUES {placeholders}", params)


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def main() -> None:
    host = require_env("DATABRICKS_HOST")
    http_path = require_env("DATABRICKS_HTTP_PATH")
    token = require_env("DATABRICKS_TOKEN")

    players = fetch_players()
    ingested_at = datetime.now(timezone.utc)
    rows = build_rows(players, ingested_at)

    with sql.connect(
        server_hostname=host,
        http_path=http_path,
        access_token=token,
    ) as conn:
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
