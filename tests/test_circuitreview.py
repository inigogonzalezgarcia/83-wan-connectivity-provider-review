import csv
import importlib.util
import json
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from circuitreview import simulate
from circuitreview.checks import common, full_months, hm, merge, review
from circuitreview.cli import OUTPUTS, main, run
from circuitreview.model import closed, load, month, month_bounds, num, role

HEAD = ["Circuit", "Site", "Service", "Provider", "LastMile", "Entry", "Role", "Mbps", "SLA", "RepairHours", "MonthlyCost", "CreditPct", "ContractEnd",
        "NoticeDays", "AutoRenew", "Owner", "LastFailoverTest"]


def _csv(path: Path, head: list[str], rows) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def line(**kw) -> dict:
    r = dict(zip(HEAD, ["P1", "Office", "Internet", "One", "One", "North", "Primary", "100", "99.9", "4", "1000", "10", "2028-01-31", "90", "Yes", "Net", ""]))
    r.update(kw)
    return r


def spare(**kw) -> dict:
    return line(**({"Circuit": "B1", "Provider": "Two", "LastMile": "Two", "Entry": "South", "Role": "Backup", "LastFailoverTest": "2026-11-02"} | kw))


def write(tmp: Path, lines=None, tier=1, status="Open", outages=(), usage=(), qos=(), reports=(), claims=(), contacts=(), settings=None) -> Path:
    _csv(tmp / "circuits.csv", HEAD, [[r[k] for k in HEAD] for r in (lines or [line(), spare()])])
    _csv(tmp / "sites.csv", ["Site", "Tier", "Status", "People"], [("Office", tier, status, 50)])
    _csv(tmp / "outages.csv", ["Circuit", "Start", "End", "ProviderTicket", "Cause", "Planned"], outages)
    _csv(tmp / "usage.csv", ["Circuit", "P95In", "P95Out"], usage)
    _csv(tmp / "qos.csv", ["Circuit", "Class", "ReservedMbps", "PeakMbps", "DropPct"], qos)
    _csv(tmp / "provider-report.csv", ["Circuit", "Month", "Availability"], reports)
    _csv(tmp / "claims.csv", ["Circuit", "Month", "Status"], claims)
    _csv(tmp / "contacts.csv", ["Provider", "Level", "LastConfirmed"], contacts)
    st = {"organisation": "Test", "review": "2026-12-24 09:00", "holidays": ["2026-12-25"]}
    (tmp / "settings.json").write_text(json.dumps(st | (settings or {})), encoding="utf-8")
    return tmp


def by(rv) -> dict:
    return {f.code: f for f in rv.findings}


def test_parsing():
    assert role("Secondary") == "backup" and role("Main") == "primary" and closed("Closed in May") and not closed("Open")
    assert month("2026-9") == "2026-09" and month("10/2026") == "2026-10" and month("2026-11-30") == "2026-11"
    assert num("1,450.50") == 1450.5 and num("99,95") == 99.95 and num("EUR 90") == 90 and num("") is None
    assert month_bounds("2026-12")[1] == datetime(2027, 1, 1) and full_months(datetime(2027, 1, 5), 2) == ["2026-11", "2026-12"]
    assert hm(192) == "3 h 12 min" and hm(45) == "45 min" and hm(120) == "2 h"


def test_time_spans():
    assert merge([(3, 5), (1, 2), (4, 8)]) == [(1, 2), (3, 8)]
    assert common([(1, 5), (8, 9)], [(4, 8), (8, 10)]) == [(4, 5), (8, 9)] and common([(1, 2)], [(2, 3)]) == []


def test_two_separate_circuits_have_no_findings(tmp_path):
    rv = review(load(write(tmp_path)))
    assert rv.findings == [] and rv.score == 100.0 and rv.status == "GREEN" and rv.sites[0]["real_backup"] == "yes"


def test_a_real_way_out(tmp_path):
    f = by(review(load(write(tmp_path, [line()]))))
    assert f["ONE-CIRCUIT"].severity == "RED"
    assert by(review(load(write(tmp_path, [line()], tier=2))))["ONE-CIRCUIT"].severity == "AMBER"
    assert by(review(load(write(tmp_path, [line()], tier=3)))) == {}
    f = by(review(load(write(tmp_path, [line(), spare(LastMile="One")]))))
    assert "last mile (One), although they are bought from 2 providers" in f["SAME-PATH"].text and "building" not in f["SAME-PATH"].text
    assert "PATH-UNKNOWN" in by(review(load(write(tmp_path, [line(Entry=""), spare()]))))
    assert "NOT-TESTED" in by(review(load(write(tmp_path, [line(), spare(LastFailoverTest="2026-06-01")]))))
    assert "SMALL-BACKUP" in by(review(load(write(tmp_path, [line(), spare(Mbps="20")], usage=[("P1", 5, 40)]))))


def test_cut_off_only_when_every_circuit_is_down_at_once(tmp_path):
    a = ("P1", "2026-11-17 07:00", "2026-11-17 10:00", "T1", "Dug up", "No")
    assert "CUT-OFF" not in by(review(load(write(tmp_path, outages=[a, ("B1", "2026-11-17 10:00", "2026-11-17 11:00", "T2", "", "No")]))))
    rv = review(load(write(tmp_path, outages=[a, ("B1", "2026-11-17 09:30", "2026-11-17 11:00", "T2", "Dug up", "No")])))
    assert "from 09:30 to 10:00 (30 min): Dug up" in by(rv)["CUT-OFF"].text and rv.sites[0]["minutes_cut_off"] == "30"


def test_sla_by_month_without_planned_work(tmp_path):
    rv = review(load(write(tmp_path, outages=[("P1", "2026-10-31 23:00", "2026-11-01 02:00", "T1", "", "No"), ("P1", "2026-09-05 01:00", "2026-09-05 05:00", "", "", "Yes"),
                                              ("P1", "2026-12-02 01:00", "2026-12-02 09:00", "T9", "", "No")])))
    got = {r["month"]: (r["down_minutes"], r["met"]) for r in rv.sla if r["circuit"] == "P1"}
    assert got == {"2026-09": ("0", "yes"), "2026-10": ("60", "no"), "2026-11": ("120", "no")}
    assert set(by(rv)) == {"SLA-MISSED", "NOT-CLAIMED"} and by(rv)["SLA-MISSED"].severity == "RED"


def test_credits_to_claim_and_too_late(tmp_path):
    out = [("P1", f"2026-{m}-10 08:00", f"2026-{m}-10 10:00", f"T{m}", "", "No") for m in ("09", "10", "11")]
    rv = review(load(write(tmp_path, outages=out, claims=[("P1", "2026-11", "Claimed")], settings={"repeated": 9})))
    assert (rv.claimable, rv.lost) == (100, 100) and [(x["month"], x["claim_by"], x["tickets"]) for x in rv.to_claim] == [("2026-10", "2026-12-30", "T10")]
    assert by(rv)["NOT-CLAIMED"].due.date().isoformat() == "2026-12-30"


def test_repairs_repeats_tickets_and_reports(tmp_path):
    out = [("P1", f"2026-11-{d} 08:00", f"2026-11-{d} {h}:00", t, "Fibre", "No") for d, h, t in (("03", "13", "T1"), ("10", "09", "T2"), ("20", "09", ""))]
    f = by(review(load(write(tmp_path, outages=out, reports=[("P1", "2026-11", "100")]))))
    assert {"LATE-REPAIR", "REPEATED", "NO-TICKET", "REPORT-DIFFERS"} <= set(f)
    assert "5 h, agreed 4 h" in f["LATE-REPAIR"].text and "3 outages" in f["REPEATED"].text and "20 Nov" in f["NO-TICKET"].text


def test_capacity_and_quality(tmp_path):
    f = by(review(load(write(tmp_path, usage=[("P1", 97, 10)], qos=[("P1", "Voice", 10, 16, 3), ("P1", "Best effort", 50, 60, 9)]))))
    assert f["NEARLY-FULL"].severity == "RED" and f["QOS-DROPS"].severity == "RED" and "needs 16 Mbps and has 10" in f["QOS-DROPS"].text


def test_contracts_and_contacts(tmp_path):
    f = by(review(load(write(tmp_path, [line(ContractEnd="2027-04-05"), spare(ContractEnd="2026-08-31", Owner="")],
                             contacts=[("One", "NOC", "2026-11-02"), ("Two", "NOC", "2025-11-02")]))))
    assert f["NOTICE-SOON"].severity == "RED" and "Tue 05 Jan 2027 (12 days left)" in f["NOTICE-SOON"].text
    assert {"OUT-OF-CONTRACT", "NO-OWNER"} <= set(f) and "Two" in f["OLD-CONTACTS"].text and "One" not in f["OLD-CONTACTS"].text
    assert set(by(review(load(write(tmp_path, status="Closed"))))) == {"CLOSED-SITE"}


def test_due_dates_skip_weekends_and_holidays(tmp_path):
    f = by(review(load(write(tmp_path, [line(ContractEnd="2027-04-05"), spare()], settings={"holidays": ["2026-12-25", "2026-12-29"]}))))
    assert f["NOTICE-SOON"].due.date().isoformat() == "2026-12-30"


def test_other_column_names(tmp_path):
    (tmp_path / "circuits.csv").write_text("Circuit ID;Office;Carrier;Bandwidth\nX1;Depot;One;100\n", encoding="utf-16")
    c = load(tmp_path).circuits[0]
    assert (c.id, c.site, c.provider, c.mbps, c.sla) == ("X1", "Depot", "One", 100, None)
    assert review(load(tmp_path)).total == 1


def test_zabbix_exporter(tmp_path, monkeypatch):
    asked = []
    t = lambda s: str(int(datetime.strptime(s, "%Y-%m-%d %H:%M").timestamp()))  # noqa: E731

    class Fake(BaseHTTPRequestHandler):
        def do_POST(self):
            q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            asked.append((q["method"], self.headers["Authorization"]))
            p, c = q["params"], [{"tag": "circuit", "value": "P1"}]
            if q["method"] == "event.get" and "eventids" in p:
                res = [{"eventid": "9", "clock": t("2026-11-17 10:18")}]
            elif q["method"] == "event.get":
                res = [{"eventid": "8", "clock": t("2026-11-17 07:06"), "r_eventid": "9", "tags": c},
                       {"eventid": "10", "clock": t("2026-11-30 23:00"), "r_eventid": "0", "tags": c}]
            elif q["method"] == "item.get":
                res = [{"itemid": "1", "tags": c + [{"tag": "direction", "value": "in"}]}, {"itemid": "2", "tags": c + [{"tag": "direction", "value": "out"}]}]
            else:
                res = [{"clock": "0", "value_avg": str(n * 1e6)} for n in range(1, 101)] if p["itemids"] == ["1"] else []
            body = json.dumps({"jsonrpc": "2.0", "result": res, "id": 1}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    spec = importlib.util.spec_from_file_location("exp", Path(__file__).parents[1] / "scripts" / "export_zabbix.py")
    exp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exp)
    monkeypatch.setenv("ZABBIX_URL", f"http://127.0.0.1:{srv.server_port}/api_jsonrpc.php")
    monkeypatch.setenv("ZABBIX_TOKEN", "secret-token")
    write(tmp_path)
    assert exp.main(["--from", "2026-09-01", "--to", "2026-12-01", "--out", str(tmp_path)]) == 0
    srv.shutdown()
    d = load(tmp_path)
    assert [(o.circuit, f"{o.start:%d %H:%M}", o.end and f"{o.end:%H:%M}") for o in d.outages] == [("P1", "17 07:06", "10:18"), ("P1", "30 23:00", None)]
    assert d.usage == {"p1": 95.0}
    assert {m for m, _ in asked} == {"event.get", "item.get", "trend.get"} and {a for _, a in asked} == {"Bearer secret-token"}
    assert "secret-token" not in "".join(f.read_text(encoding="utf-8") for f in tmp_path.glob("*.csv"))


def test_demo_end_to_end(tmp_path):
    simulate.write(tmp_path / "data")
    sm = run(tmp_path / "data", tmp_path / "out")
    assert (sm["status"], sm["score"], sm["clean"], sm["items"], sm["sites"], sm["real"], sm["cut_off"]) == ("RED", 34.6, 9, 26, 14, 7, 1)
    assert (sm["outages"], sm["missed"], sm["months"], sm["claimable"], sm["lost"], sm["idle"]) == (11, 7, 69, 925.5, 110, 850)
    assert (sm["red"], sm["amber"], sm["decisions"]) == (7, 20, 6)
    for f in ("report.html", "circuit-pack.md", "findings.csv", "actions.csv", *OUTPUTS):
        assert (tmp_path / "out" / f).stat().st_size > 100
    assert main(["review", str(tmp_path / "data"), "--out", str(tmp_path / "o2")]) == 0
    assert main(["review", str(tmp_path / "missing")]) == 2


def test_demo_is_deterministic(tmp_path):
    simulate.write(tmp_path / "a")
    simulate.write(tmp_path / "b")
    files = sorted(f.name for f in (tmp_path / "a").iterdir())
    assert len(files) == 9 and all((tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes() for f in files)
