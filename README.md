# premier-data-lab

Weekly Premier League data lab tracking Latino and Spanish-speaking players — built with Databricks and dbt to power dashboards, player comparisons, and podcast storylines.

**Status:** Bronze complete (`fpl_players`, `fpl_fixtures`, `fpl_player_gameweek`, `fpl_teams`, `fpl_gameweeks` landed and verified); Silver staging complete (`stg_fpl_players`, `stg_fpl_teams`, `stg_fpl_gameweeks`, `stg_fpl_fixtures`, and `stg_fpl_player_gameweek` built and tested); Gold dimensional core complete (`dim_team`, `dim_gameweek`, `dim_player`, `fct_player_gameweek`, `fct_fixture`); curated roster seed (`roster_players`) and Gold mart (`mart_latino_form`) built and verified; dashboard/weekly brief next.

## Architecture

| Layer | Schema | Tooling | Purpose |
| --- | --- | --- | --- |
| **Bronze** | `workspace.bronze` | Python (`scripts/`) | Append-only raw API snapshots (metadata + keys + untouched JSON `payload`) |
| **Silver** | `workspace.silver` | dbt (`views`) | Deduplicated, typed football entities; fantasy-only fields dropped |
| **Gold** | `workspace.gold` | dbt (`tables`) | Analytics-ready marts for dashboards and weekly storylines |

### Design principles
- **Football-first:** The Fantasy Premier League (FPL) API is used as a free, reliable source of match/player stats, not as the domain model. Silver strips fantasy-only fields (prices, ownership, transfers) and keeps football metrics.
- **Hybrid raw Bronze:** Each Bronze row stores typed metadata (`season`, `ingested_at`, `source_name`, `payload_hash`), stable entity keys, and the untouched JSON record in `payload`. This protects ingestion from between-season API schema drift while keeping dbt joins and deduplication simple.
- **Append-only snapshots:** Re-running an ingestion script appends a new snapshot with a new `ingested_at` timestamp; Silver selects the latest snapshot per grain.

## Local setup

Requires **Python 3.12+** and a Databricks workspace with a SQL Warehouse.

```powershell
# 1. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install pinned dependencies
pip install -r requirements.txt
```

### Credentials
- **dbt:** Configure `~/.dbt/profiles.yml` with profile `premier_data_lab` (never committed):
  ```yaml
  premier_data_lab:
    target: dev
    outputs:
      dev:
        type: databricks
        catalog: workspace
        schema: silver
        host: <workspace-hostname-without-https>
        http_path: /sql/1.0/warehouses/<warehouse-id>
        token: <personal-access-token>
        threads: 4
  ```
  Verify with:
  ```powershell
  dbt debug --project-dir dbt
  ```
- **Ingestion scripts:** Set the environment variables listed in [`.env.example`](.env.example) in your shell session (never commit real tokens):
  ```powershell
  $env:DATABRICKS_HOST = "<workspace-hostname-without-https>"
  $env:DATABRICKS_HTTP_PATH = "/sql/1.0/warehouses/<warehouse-id>"
  $env:DATABRICKS_TOKEN = "<personal-access-token>"
  ```

## Running ingestion

```powershell
# Inspect raw FPL API payload shapes locally (writes to gitignored data/raw/)
.\.venv\Scripts\python.exe scripts\inspect_fpl.py

# Land a snapshot of FPL players into workspace.bronze.fpl_players
.\.venv\Scripts\python.exe scripts\ingest_fpl_players.py

# Land a snapshot of FPL fixtures and all finished + data_checked gameweeks
.\.venv\Scripts\python.exe scripts\ingest_fpl_fixtures_live.py

# Land a snapshot of FPL teams and gameweeks into workspace.bronze.fpl_teams and fpl_gameweeks
.\.venv\Scripts\python.exe scripts\ingest_fpl_teams_gameweeks.py
```

## Running tests

```powershell
# Install dev dependencies (pytest)
pip install -r requirements-dev.txt

# Run unit tests (no Databricks or network required)
.\.venv\Scripts\python.exe -m pytest -q
```

CI runs `pytest` and `dbt parse` on every push and pull request.
