"""Ingest FPL fixtures and per-gameweek player stats into Bronze.

Fixtures: full snapshot each run (scores/kickoffs change).
Live: every finished + data_checked gameweek, discovered from
bootstrap events; backfill and weekly runs share this path.
Append-only hybrid-raw rows, same pattern as ingest_fpl_players.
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
FIXTURES_TABLE = f"{CATALOG}.{SCHEMA}.fpl_fixtures"
LIVE_TABLE = f"{CATALOG}.{SCHEMA}.fpl_player_gameweek"
BASE = "https://fantasy.premierleague.com/api"
BATCH_SIZE = 500


def fetch(path: str) -> dict | list:
    req = urllib.request.Request(
        f"{BASE}/{path}",
        headers={"User-Agent": "premier-data-lab/0.1 (personal project)"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def payload_and_hash(record: dict) -> tuple[str, str]:
    payload = json.dumps(record, sort_keys=True, ensure_ascii=False)
    return payload, hashlib.sha256(payload.encode("utf-8")).hexdigest()


def insert_batches(cur, table: str, rows: list[tuple], width: int) -> None:
    placeholder = "(" + ", ".join(["?"] * width) + ")"
    total = len(rows)
    for i in range(0, total, BATCH_SIZE):
        batch = rows[i : i + BATCH_SIZE]
        cur.execute(
            f"INSERT INTO {table} VALUES " + ", ".join([placeholder] * len(batch)),
            [v for row in batch for v in row],
        )
        done = min(i + len(batch), total)
        print(f"  {table}: {done}/{total} rows inserted")


def fixture_rows(fixtures: list[dict], ingested_at: datetime) -> list[tuple]:
    if len(fixtures) != 380:
        raise ValueError(f"expected 380 fixtures, got {len(fixtures)}")
    if not all("code" in f and "id" in f and "event" in f for f in fixtures):
        raise ValueError("missing required keys in fixture records")
    codes = [f["code"] for f in fixtures]
    if len(codes) != len(set(codes)):
        raise ValueError("fixture codes not unique")
    rows = []
    for f in fixtures:
        payload, h = payload_and_hash(f)
        rows.append((
            SEASON,
            ingested_at,
            "fpl_fixtures",
            h,
            f["code"],
            f["id"],
            f["event"],
            payload,
        ))
    return rows


def live_rows(checked_gws: list[int], ingested_at: datetime) -> list[tuple]:
    rows = []
    for gw in checked_gws:
        elements = fetch(f"event/{gw}/live/")["elements"]
        if len(elements) < 500:
            raise ValueError(f"GW{gw}: suspicious player count {len(elements)}")
        if not all("id" in e and "stats" in e for e in elements):
            raise ValueError(f"GW{gw}: missing required keys in live element records")
        ids = [e["id"] for e in elements]
        if len(ids) != len(set(ids)):
            raise ValueError(f"GW{gw}: player ids not unique")
        for e in elements:
            payload, h = payload_and_hash(e)
            rows.append((
                SEASON,
                ingested_at,
                "fpl_event_live",
                h,
                gw,
                e["id"],
                payload,
            ))
        print(f"GW{gw}: {len(elements)} players")
    return rows


def main() -> None:
    host = require_env("DATABRICKS_HOST")
    http_path = require_env("DATABRICKS_HTTP_PATH")
    token = require_env("DATABRICKS_TOKEN")

    bootstrap = fetch("bootstrap-static/")
    checked = sorted(
        e["id"] for e in bootstrap["events"] if e["finished"] and e["data_checked"]
    )
    if not checked:
        raise ValueError("no finished + data_checked gameweeks")
    print(f"checked gameweeks: GW{min(checked)}-GW{max(checked)} ({len(checked)} total)")

    ingested_at = datetime.now(timezone.utc)
    fixtures = fixture_rows(fetch("fixtures/"), ingested_at)
    live = live_rows(checked, ingested_at)

    with sql.connect(
        server_hostname=host,
        http_path=http_path,
        access_token=token,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA}")
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {FIXTURES_TABLE} (
                    season STRING,
                    ingested_at TIMESTAMP,
                    source_name STRING,
                    payload_hash STRING,
                    fixture_code BIGINT,
                    fixture_id BIGINT,
                    gameweek_id BIGINT,
                    payload STRING
                ) USING DELTA
            """)
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {LIVE_TABLE} (
                    season STRING,
                    ingested_at TIMESTAMP,
                    source_name STRING,
                    payload_hash STRING,
                    gameweek_id BIGINT,
                    player_id BIGINT,
                    payload STRING
                ) USING DELTA
            """)
            insert_batches(cur, FIXTURES_TABLE, fixtures, 8)
            insert_batches(cur, LIVE_TABLE, live, 7)

    print(
        f"inserted {len(fixtures)} rows into {FIXTURES_TABLE} "
        f"(ingested_at={ingested_at.isoformat()})"
    )
    print(
        f"inserted {len(live)} rows into {LIVE_TABLE} "
        f"(ingested_at={ingested_at.isoformat()})"
    )


if __name__ == "__main__":
    main()
