"""Inspect FPL payload shapes before designing Bronze.

Downloads bootstrap-static, fixtures and the latest finished
gameweek live payload to data/raw/ (gitignored), then prints
keys, counts and field types. Read-only against the API.
"""

import json
import urllib.request
from collections import Counter
from pathlib import Path

BASE = "https://fantasy.premierleague.com/api"
OUT = Path(__file__).resolve().parents[1] / "data/raw"
OUT.mkdir(parents=True, exist_ok=True)


def fetch(name, path):
    req = urllib.request.Request(
        f"{BASE}/{path}",
        headers={"User-Agent": "premier-data-lab/0.1 (personal project)"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    (OUT / f"{name}.json").write_text(json.dumps(payload), encoding="utf-8")
    print(f"{name}: saved data/raw/{name}.json")
    return payload


bootstrap = fetch("bootstrap", "bootstrap-static/")
print("bootstrap keys:", sorted(bootstrap.keys()))
for key in ("elements", "teams", "events", "element_types"):
    print(f"  {key}: {len(bootstrap[key])}")

events = bootstrap["events"]
for e in events:
    if e["is_current"] or e["is_next"] or e["is_previous"]:
        print(
            f"  GW{e['id']}: current={e['is_current']} next={e['is_next']} "
            f"previous={e['is_previous']} finished={e['finished']} "
            f"data_checked={e.get('data_checked')} deadline={e['deadline_time']}"
        )

finished = [e["id"] for e in events if e["finished"] and e.get("data_checked")]
latest_gw = max(finished) if finished else None
print("latest finished+checked GW:", latest_gw)

player = bootstrap["elements"][0]
print("element fields:", sorted(player.keys()))
for field in (
    "id", "code", "opta_code", "region", "team", "team_code",
    "element_type", "minutes", "goals_scored", "assists",
    "expected_goals", "expected_assists", "form", "now_cost",
    "selected_by_percent", "total_points", "status",
):
    value = player.get(field)
    print(f"  {field}: {value!r} ({type(value).__name__})")

codes = [p["code"] for p in bootstrap["elements"]]
print("player codes unique:", len(codes) == len(set(codes)), f"({len(codes)} players)")

regions = {p.get("region") for p in bootstrap["elements"]}
null_regions = sum(1 for p in bootstrap["elements"] if p.get("region") is None)
print(
    "regions present:",
    sorted(r for r in regions if r is not None)[:20],
    f"(null_count={null_regions})",
)

fixtures = fetch("fixtures", "fixtures/")
print(f"fixtures: {len(fixtures)} rows")
print("fixture fields:", sorted(fixtures[0].keys()))
print("fixtures with null event:", sum(1 for f in fixtures if f["event"] is None))
print("fixtures per event (first 5):", Counter(f["event"] for f in fixtures).most_common(5))

if latest_gw:
    live = fetch(f"live_gw{latest_gw}", f"event/{latest_gw}/live/")
    elements = live["elements"]
    print(f"live GW{latest_gw}: {len(elements)} players")
    print("live element keys:", sorted(elements[0].keys()))
    print("live stats fields:", sorted(elements[0]["stats"].keys()))
    played = [e for e in elements if e["stats"]["minutes"] > 0]
    print(f"  players with minutes > 0: {len(played)}")
    if played:
        print("  sample explain:", json.dumps(played[0].get("explain"))[:300])
