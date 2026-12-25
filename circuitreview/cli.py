"""Command line: `demo` writes the fictional Wide World Importers data to sample_data/ and builds the outputs; `review`
runs on your own files."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import report, simulate
from .checks import pl, review, summary
from .model import load

OUTPUTS = {"circuits.csv": ("circuits", ["circuit", "site", "tier", "service", "provider", "last_mile", "entry", "role", "mbps", "busy_pct", "sla", "outages",
                                         "down_minutes", "months_missed", "monthly_cost", "contract_end", "owner", "findings"]),
           "sites.csv": ("sites", ["site", "tier", "people", "circuits", "providers", "real_backup", "last_test", "minutes_cut_off", "monthly_cost", "to_fix"]),
           "sla.csv": ("sla", ["circuit", "site", "provider", "month", "sla", "measured", "reported", "down_minutes", "met", "credit", "claim"]),
           "to-claim.csv": ("to_claim", ["claim_by", "circuit", "site", "provider", "month", "credit", "tickets"]),
           "contracts.csv": ("contracts", ["notice_by", "circuit", "site", "provider", "contract_end", "renews_itself", "monthly_cost", "owner", "months_missed"]),
           "providers.csv": ("providers", ["provider", "circuits", "monthly_cost", "outages", "down_minutes", "avg_repair_hours", "late_repairs", "months_met"])}


def run(data: Path, out: Path, title: str | None = None) -> dict:
    d = load(data)
    rv = review(d)
    title = title or f"{d.settings.organisation} · WAN and connectivity provider review"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.html").write_text(report.render_html(d, rv, title), encoding="utf-8")
    (out / "circuit-pack.md").write_text(report.pack_md(d, rv, title), encoding="utf-8")
    for name, (attr, head) in OUTPUTS.items():
        report.write_csv(out / name, getattr(rv, attr), head)
    report.write_findings(rv, out / "findings.csv")
    report.write_actions(rv, out / "actions.csv")
    return summary(d, rv) | {"currency": d.settings.currency}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="circuitreview", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    dm = sub.add_parser("demo", help="write the fictional data to sample_data/ and build the outputs")
    dm.add_argument("--data", type=Path, default=Path("sample_data"))
    dm.add_argument("--out", type=Path, default=Path("output"))
    rv = sub.add_parser("review", help="build the outputs from your own files")
    rv.add_argument("data", type=Path, help="folder with circuits.csv, and optionally sites.csv, outages.csv, usage.csv, qos.csv, provider-report.csv, "
                    "claims.csv, contacts.csv and settings.json")
    rv.add_argument("--out", type=Path, default=Path("output"))
    rv.add_argument("--title", help="title of the report and the pack")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            simulate.write(a.data)
            sm = run(a.data, a.out)
        else:
            sm = run(a.data, a.out, a.title)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"{sm['status']}: {sm['score']} % of the circuits with nothing to fix ({sm['clean']} of {sm['items']}), {sm['real']} of {sm['sites']} sites with a real "
          f"backup, {sm['cut_off']} cut off, {pl(sm['outages'], 'outage')}, {sm['missed']} of {sm['months']} circuit-months below the SLA, "
          f"{sm['currency']} {sm['claimable']:,.0f} to claim, {sm['red']} red and {sm['amber']} amber findings, {pl(sm['decisions'], 'decision')}")
    print(f"outputs in {a.out}/: report.html, circuit-pack.md, {', '.join(OUTPUTS)}, findings.csv, actions.csv")
    return 0
