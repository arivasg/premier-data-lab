"""Shared helpers for FPL Bronze ingestion scripts."""

import hashlib
import json
import os
import urllib.request

from databricks import sql

SEASON = os.environ.get("FPL_SEASON", "2026-27")
CATALOG = os.environ.get("DATABRICKS_CATALOG", "workspace")
SCHEMA = "bronze"
FPL_BASE_URL = "https://fantasy.premierleague.com/api"
USER_AGENT = "premier-data-lab/0.1 (personal project)"
DEFAULT_BATCH_SIZE = 500
MAX_BATCH_CHARS = 700_000  # stay safely under Databricks' 1,048,576-char param limit


def fetch(path: str) -> dict | list:
    req = urllib.request.Request(
        f"{FPL_BASE_URL}/{path}",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def get_databricks_config() -> dict[str, str]:
    return {
        "server_hostname": require_env("DATABRICKS_HOST"),
        "http_path": require_env("DATABRICKS_HTTP_PATH"),
        "access_token": require_env("DATABRICKS_TOKEN"),
    }


def connect_databricks(config: dict[str, str]):
    return sql.connect(**config)


def payload_and_hash(record: dict) -> tuple[str, str]:
    payload = json.dumps(record, sort_keys=True, ensure_ascii=False)
    return payload, hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _row_param_chars(row: tuple) -> int:
    return sum(len(str(v)) for v in row if v is not None)


def insert_batches(
    cur,
    table: str,
    rows: list[tuple],
    batch_size: int = DEFAULT_BATCH_SIZE,
    max_batch_chars: int = MAX_BATCH_CHARS,
) -> None:
    if not rows:
        return
    width = len(rows[0])
    placeholder = "(" + ", ".join(["?"] * width) + ")"
    total = len(rows)
    done = 0
    batch: list[tuple] = []
    batch_chars = 0

    def flush() -> None:
        nonlocal done, batch, batch_chars
        cur.execute(
            f"INSERT INTO {table} VALUES " + ", ".join([placeholder] * len(batch)),
            [v for row in batch for v in row],
        )
        done += len(batch)
        print(f"  {table}: {done}/{total} rows inserted")
        batch = []
        batch_chars = 0

    for row in rows:
        row_chars = _row_param_chars(row)
        if batch and (len(batch) >= batch_size or batch_chars + row_chars > max_batch_chars):
            flush()
        batch.append(row)
        batch_chars += row_chars

    if batch:
        flush()
