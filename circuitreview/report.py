"""Outputs: report.html (score and tiles, decisions, every finding by area, the sites, the providers and the circuits),
circuit-pack.md (one page for the service review) and the CSVs: circuits, sites, sla, to-claim, contracts, providers,
findings and actions."""
from __future__ import annotations

import csv
import html
from pathlib import Path

from .checks import AREAS, Review, pl, summary
from .model import FILES, Data, month_bounds

e = html.escape


def write_csv(path: Path, rows: list[dict], header: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows([{k: ("" if r.get(k) is None else r.get(k)) for k in header} for r in rows])


def _when(x) -> str:
    return "" if not x else f"{x:%a %d %b %Y}"


def write_findings(rv: Review, path: Path) -> None:
    write_csv(path, [{"severity": f.severity, "area": AREAS[f.area], "code": f.code, "subject": f.subject, "finding": f.text, "owner": f.owner,
                      "due": f.due.strftime("%Y-%m-%d") if f.due else "", "action": f.action} for f in rv.findings],
              ["severity", "area", "code", "subject", "finding", "owner", "due", "action"])


def write_actions(rv: Review, path: Path) -> None:
    write_csv(path, [{"ref": f"A{n:03d}", "severity": f.severity, "action": f.action, "subject": f.subject, "owner": f.owner,
                      "due": f.due.strftime("%Y-%m-%d") if f.due else "", "done": ""} for n, f in enumerate(rv.findings, 1)],
              ["ref", "severity", "action", "subject", "owner", "due", "done"])


def _trend(d: Data, rv: Review) -> str:
    p = d.settings.previous_score
    if p is None:
        return ""
    diff = round(rv.score - p, 1)
    return f"{'+' if diff >= 0 else ''}{diff} points on the last review ({p} %)"


def _money(d: Data, x: float) -> str:
    return f"{d.settings.currency} {x:,.0f}"


def _period(rv: Review) -> str:
    a, b = month_bounds(rv.months[0])[0], month_bounds(rv.months[-1])[0]
    return f"{a:%B %Y}" if a == b else f"{a:%B} to {b:%B %Y}" if a.year == b.year else f"{a:%B %Y} to {b:%B %Y}"


def pack_md(d: Data, rv: Review, title: str) -> str:
    s, sm = d.settings, summary(d, rv)
    out = [f"# {title}", "", f"Review of {s.review:%a %d %b %Y %H:%M} · service from {_period(rv)} · {pl(sm['items'], 'circuit')} · {pl(sm['sites'], 'open site')} "
           f"({sm['tier1']} tier 1) · {pl(sm['providers'], 'provider')} · {_money(d, sm['cost'])} a month", "",
           f"**Result: {rv.status}** · circuits with nothing to fix **{rv.score} %** ({sm['clean']} of {sm['items']})"
           + (f" · {_trend(d, rv)}" if _trend(d, rv) else ""), "", "## Decisions", ""]
    out += [f"{n}. **{x['decision']}** — {x['detail']} · {x['owner']} · by {_when(x['due'])}" for n, x in enumerate(rv.decisions, 1)] or ["None this time."]
    out += ["", "## Red findings", ""]
    out += [f"- **{f.code}** · {f.text} → {f.action} · {f.owner} · by {_when(f.due)}" for f in rv.findings if f.severity == "RED"] or ["None."]
    out += ["", "## Amber findings", ""]
    out += [f"- **{f.code}** · {f.text}" for f in rv.findings if f.severity == "AMBER"] or ["None."]
    out += ["", "## To claim", ""]
    out += [f"- {x['circuit']} ({x['provider']}), {x['month']}: {s.currency} {float(x['credit']):,.2f}, by {x['claim_by']}" + (f" · {x['tickets']}" if x["tickets"] else "")
            for x in rv.to_claim] or ["Nothing."]
    out += ["", "## Providers", "", "| Provider | Circuits | A month | Outages | Minutes down | Average repair | Late repairs | Months within SLA |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    out += [f"| {x['provider']} | {x['circuits']} | {_money(d, float(x['monthly_cost']))} | {x['outages']} | {x['down_minutes']} | "
            f"{x['avg_repair_hours'] + ' h' if x['avg_repair_hours'] else ''} | {x['late_repairs']} | {x['months_met']} |" for x in rv.providers]
    out += ["", "## Sites", "", "| Site | Tier | Circuits | Real backup | Last failover test | Minutes cut off |", "|---|---:|---:|---|---|---:|"]
    out += [f"| {x['site']} | {x['tier']} | {x['circuits']} | {x['real_backup']} | {x['last_test']} | {x['minutes_cut_off']} |" for x in rv.sites]
    out += ["", "## Headlines", "", f"- {sm['real']} of {sm['sites']} sites have two circuits with nothing in common that we know of.",
            f"- {pl(sm['outages'], 'outage')} in the period; {sm['missed']} of {sm['months']} circuit-months below the SLA.",
            f"- {_money(d, sm['claimable'])} of credits still to claim, {_money(d, sm['lost'])} lost because the date passed, and {_money(d, sm['idle'])} a month paid at "
            "closed sites.", f"- {sm['red']} red and {sm['amber']} amber findings, {pl(sm['decisions'], 'decision')}."]
    out += ["", "## Sources", ""] + [f"- {FILES[k]} ({k}): {pl(v, 'row')}" for k, v in d.files.items()]
    out += ["", "## Notes", "", "- Availability is measured over each full calendar month, without planned maintenance. The contract decides how it is really counted.",
            "- The score is the share of circuits with no finding.",
            "- Every circuit: circuits.csv; month by month: sla.csv; notice dates: contracts.csv; every finding and action: findings.csv and actions.csv.", ""]
    return "\n".join(out)


CSS = """
:root{--bg:#f2eee6;--card:#fbf8f3;--ink:#0e1a24;--muted:#5d6670;--line:#e2dccf;--ok:#1e7a4c;--warn:#a46200;--bad:#b42318;--track:#e8e2d6}
@media (prefers-color-scheme:dark){:root{--bg:#0e1a24;--card:#142331;--ink:#f2eee6;--muted:#a9b3bb;--line:#24364a;--ok:#4cc38a;
--warn:#f0a83a;--bad:#f2685c;--track:#2b333b}}
*{box-sizing:border-box}body{border-top:4px solid #c4672b}h1{font-weight:800;letter-spacing:-.025em;text-transform:uppercase;line-height:1.05}h1::before{content:"IGG · IT Ops toolkit";display:block;font:600 11px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.14em;text-transform:uppercase;color:#c4672b;margin-bottom:10px}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1100px;margin:0 auto;padding:28px 18px 60px}h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:34px 0 12px}
.muted{color:var(--muted)}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:20px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}.tile b{display:block;font-size:24px;white-space:nowrap}
.overall{display:inline-block;margin-top:14px;padding:6px 14px;border-radius:99px;font-weight:700;border:2px solid currentColor}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}tr:last-child td{border-bottom:0}.wrap{overflow-x:auto}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.pill{display:inline-block;white-space:nowrap;padding:1px 8px;border-radius:99px;font-size:12px;font-weight:600;border:1px solid currentColor}
.red{color:var(--bad)}.amber{color:var(--warn)}.green{color:var(--ok)}.grey{color:var(--muted)}td.fix{font-size:13px;color:var(--muted);min-width:200px;max-width:340px}
.bar{display:inline-block;width:90px;height:8px;border-radius:4px;background:var(--track);vertical-align:middle;margin-right:8px;overflow:hidden}
.code{white-space:nowrap;font-size:13px}.subj{min-width:110px;overflow-wrap:normal;white-space:nowrap}.bar i{display:block;height:100%}.brk{overflow-wrap:anywhere;word-break:break-word}footer{margin-top:40px;font-size:13px}
"""


COLOUR = {"RED": "red", "AMBER": "amber", "GREEN": "green", "yes": "green", "no": "red", "unknown": "amber"}


def _codes(x: str) -> str:
    return " ".join(f"<span class='code'>{e(c)}</span>" for c in x.split())


def _pill(x: str) -> str:
    return f"<span class='pill {COLOUR.get(x, 'grey')}'>{e(x)}</span>"


def _table(head: list[str], rows: list[str], empty: str = "Nothing to show.") -> str:
    if not rows:
        rows = [f"<tr><td colspan='{len(head)}'>{e(empty)}</td></tr>"]
    return "<div class='wrap'><table><tr>" + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>" + "".join(rows) + "</table></div>"


def _bar(p) -> str:
    c = "ok" if (p or 0) >= 95 else "warn" if (p or 0) >= 85 else "bad"
    return "" if p is None else f"<span class='bar'><i style='width:{p}%;background:var(--{c})'></i></span>"


def render_html(d: Data, rv: Review, title: str) -> str:
    s, sm = d.settings, summary(d, rv)
    h = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
         f"<title>{e(title)}</title><style>{CSS}</style></head><body><main>",
         f"<h1>{e(title)}</h1><p class='muted'>Review of {s.review:%a %d %b %Y %H:%M} · service from {_period(rv)} · "
         + ", ".join(f"{FILES[k]} ({v})" for k, v in d.files.items())
         + "</p>", f"<span class='overall {rv.status.lower()}'>{rv.status} · {rv.score} % of the circuits with nothing to fix</span>"
         + (f" <span class='muted'>{e(_trend(d, rv))}</span>" if _trend(d, rv) else ""), "<div class='tiles'>"]
    tiles = [("Circuits", sm["items"]), ("Nothing to fix", f"{sm['clean']} of {sm['items']}"), ("Sites with a real backup", f"{sm['real']} of {sm['sites']}"),
             ("Sites cut off", sm["cut_off"]), ("Outages", sm["outages"]), ("Months below SLA", f"{sm['missed']} of {sm['months']}"),
             ("Still to claim", _money(d, sm["claimable"])), ("A month", _money(d, sm["cost"])), ("Red / amber", f"{sm['red']} / {sm['amber']}"),
             ("Decisions", sm["decisions"])]
    h += [f"<div class='tile'><span class='muted'>{e(k)}</span><b>{e(str(v))}</b></div>" for k, v in tiles] + ["</div>"]
    h.append("<h2>Decisions</h2>")
    h.append(_table(["Decision", "Detail", "Owner", "Due"], [f"<tr><td><b>{e(x['decision'])}</b></td><td class='brk'>{e(x['detail'])}</td>"
                    f"<td>{e(x['owner'])}</td><td class='num'>{e(_when(x['due']))}</td></tr>" for x in rv.decisions], "No decisions this time."))
    for area, label in AREAS.items():
        fs = [f for f in rv.findings if f.area == area]
        h.append(f"<h2>{e(label)} <span class='muted'>({len(fs)})</span></h2>")
        h.append(_table(["", "Code", "Finding", "Action", "Owner", "Due"], [f"<tr><td>{_pill(f.severity)}</td><td class='code'>{e(f.code)}</td>"
                        f"<td class='brk'>{e(f.text)}</td><td class='fix'>{e(f.action)}</td><td>{e(f.owner)}</td>"
                        f"<td class='num'>{e(_when(f.due))}</td></tr>" for f in fs], "Nothing to report."))
    h.append("<h2>Providers</h2>")
    h.append(_table(["Provider", "Circuits", "A month", "Outages", "Minutes down", "Average repair", "Late repairs", "Months within SLA"],
                    [f"<tr><td class='subj'><b>{e(x['provider'])}</b></td><td class='num'>{x['circuits']}</td><td class='num'>{e(_money(d, float(x['monthly_cost'])))}</td>"
                     f"<td class='num'>{x['outages']}</td><td class='num'>{x['down_minutes']}</td><td class='num'>{x['avg_repair_hours'] + ' h' if x['avg_repair_hours'] else ''}</td>"
                     f"<td class='num'>{x['late_repairs']}</td><td>{_bar(x['months_met_pct'])}{e(x['months_met'])}</td></tr>" for x in rv.providers]))
    h.append("<h2>Sites</h2>")
    h.append(_table(["Site", "People", "Circuits", "Real backup", "Last failover test", "Minutes cut off", "A month", "To fix"],
                    [f"<tr><td class='subj'><b>{e(x['site'])}</b><br><span class='muted'>tier {x['tier']}</span></td><td class='num'>{x['people']}</td>"
                     f"<td class='num'>{x['circuits']}</td><td>{_pill(x['real_backup']) if x['real_backup'] else ''}</td><td class='num'>{x['last_test']}</td>"
                     f"<td class='num'>{x['minutes_cut_off']}</td><td class='num'>{e(_money(d, float(x['monthly_cost'])))}</td><td class='num'>{x['to_fix']}</td></tr>"
                     for x in rv.sites]))
    act = [r for r in rv.circuits if r["findings"]]
    h.append(f"<h2>Circuits to act on <span class='muted'>({len(act)} of {rv.total})</span></h2>")
    h.append(_table(["Circuit", "Provider", "Line", "Busy hour", "Minutes down", "Contract ends", "Findings"],
                    [f"<tr><td class='subj'><b>{e(r['circuit'])}</b><br><span class='muted'>{e(r['site'])}</span></td><td>{e(r['provider'])}<br>"
                     f"<span class='muted'>last mile: {e(r['last_mile']) or 'unknown'}</span></td><td>{e(r['service'])}<br><span class='muted'>{r['mbps'] or 0:g} Mbps · {e(r['role'])}"
                     f"</span></td><td class='num'>{'' if r['busy_pct'] is None else format(r['busy_pct'], 'g') + ' %'}</td><td class='num'>{r['down_minutes']}</td>"
                     f"<td class='num'>{e(r['contract_end'])}</td><td>{_codes(r['findings'])}</td></tr>" for r in act]))
    h.append("<p class='muted'>Every circuit is in circuits.csv, the SLA month by month in sla.csv, the credits to ask for in to-claim.csv and the notice dates, in "
             "order, in contracts.csv.</p>")
    h.append("<footer class='muted'>Read from the circuit list, the outages and traffic measured by monitoring, the QoS counters, the provider reports, the claims and "
             "the escalation contacts. The limits and the owners are this organisation's own (settings.json).</footer></main></body></html>")
    return "\n".join(h)
