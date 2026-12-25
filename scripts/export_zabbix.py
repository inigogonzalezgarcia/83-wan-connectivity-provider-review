#!/usr/bin/env python3
"""Read-only export from the Zabbix API: the outages (outages.csv) and the busy-hour traffic (usage.csv) of each circuit.

Tag the trigger that says a circuit is down with `circuit: <ID>`, and its two traffic items (bits per second) with
`circuit: <ID>` and `direction: in` or `direction: out`. The token is read from the environment and never written to disk.

  export ZABBIX_URL=https://zabbix.example.com/api_jsonrpc.php ZABBIX_TOKEN=...
  python scripts/export_zabbix.py --from 2026-09-01 --to 2026-12-01 --out data/
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path


def call(url: str, token: str, method: str, params: dict):
    if not method.endswith(".get"):
        raise ValueError("read only")
    body = json.dumps({"jsonrpc": "2.0", "method": method, "params": params, "id": 1}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json-rpc", "Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.load(r)
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error'].get('data') or out['error'].get('message')}")
    return out["result"]


def tag(row: dict, name: str) -> str:
    return next((t["value"] for t in row.get("tags", []) if t["tag"].lower() == name), "")


def p95(values: list[float]) -> float:
    """The 95th percentile: 5 % of the hours were busier."""
    v = sorted(values)
    return v[max(0, math.ceil(0.95 * len(v)) - 1)] if v else 0.0


def outages(api, tag_name: str, a: int, b: int) -> list[list[str]]:
    evs = api("event.get", {"output": ["eventid", "clock", "r_eventid"], "selectTags": "extend", "source": 0, "object": 0, "value": 1, "time_from": a,
                            "time_till": b, "tags": [{"tag": tag_name, "operator": 4}], "sortfield": ["clock"]})
    back = [e["r_eventid"] for e in evs if e.get("r_eventid", "0") != "0"]
    ends = {e["eventid"]: int(e["clock"]) for e in api("event.get", {"output": ["eventid", "clock"], "eventids": back})} if back else {}

    def t(x) -> str:
        return datetime.fromtimestamp(int(x)).strftime("%Y-%m-%d %H:%M") if x else ""
    return [[tag(e, tag_name), t(e["clock"]), t(ends.get(e.get("r_eventid"))), "", "", ""] for e in evs if tag(e, tag_name)]


def usage(api, tag_name: str, a: int, b: int) -> list[list]:
    items = api("item.get", {"output": ["itemid", "units"], "selectTags": "extend", "tags": [{"tag": tag_name, "operator": 4}, {"tag": "direction", "operator": 4}]})
    peak = defaultdict(dict)
    for i in items:
        rows = api("trend.get", {"output": ["clock", "value_avg"], "itemids": [i["itemid"]], "time_from": a, "time_till": b})
        way = tag(i, "direction").lower()
        if tag(i, tag_name) and way in ("in", "out"):
            peak[tag(i, tag_name)][way] = round(p95([float(r["value_avg"]) for r in rows]) / 1e6, 1)
    return [[k, v.get("in", 0), v.get("out", 0)] for k, v in sorted(peak.items())]


def write(path: Path, head: list[str], rows: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)
    print(f"{path}: {len(rows)} rows")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--from", dest="start", required=True, help="first day, 2026-09-01")
    p.add_argument("--to", dest="end", required=True, help="the day after the last one, 2026-12-01")
    p.add_argument("--tag", default="circuit", help="the tag that carries the circuit ID")
    p.add_argument("--out", type=Path, default=Path("data"))
    a = p.parse_args(argv)
    url, token = os.environ.get("ZABBIX_URL"), os.environ.get("ZABBIX_TOKEN")
    if not url or not token:
        print("error: set ZABBIX_URL and ZABBIX_TOKEN", file=sys.stderr)
        return 2
    lo, hi = (int(datetime.strptime(x, "%Y-%m-%d").timestamp()) for x in (a.start, a.end))

    def api(method, params):
        return call(url, token, method, params)
    a.out.mkdir(parents=True, exist_ok=True)
    write(a.out / "outages.csv", ["Circuit", "Start", "End", "ProviderTicket", "Cause", "Planned"], outages(api, a.tag, lo, hi - 1))
    write(a.out / "usage.csv", ["Circuit", "P95In", "P95Out"], usage(api, a.tag, lo, hi - 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
