"""Fictional demo data: Wide World Importers, a made-up importer of home and garden goods with its head office in Madrid,
warehouses in Getafe and Zaragoza, a contact centre in Valencia and offices and showrooms in Spain, Portugal, France and
Italy, reviewing its circuits on Thursday 24 December 2026 at 09:00. The carriers, the prices and the figures are invented,
and the problems are placed on purpose. Nothing is random: the files are always the same."""
from __future__ import annotations

import csv
import json
from pathlib import Path

# site, tier, status, people, owner
SITES = [
    ("Madrid head office", 1, "Open", 420, "Network team"), ("Getafe warehouse", 1, "Open", 260, "Warehouse IT"), ("Valencia contact centre", 1, "Open", 180, "Voice team"),
    ("Barcelona office", 2, "Open", 110, "Network team"), ("Lisbon office", 2, "Open", 90, "Network team"), ("Zaragoza warehouse", 2, "Open", 85, "Warehouse IT"),
    ("Milan office", 2, "Open", 70, "Network team"), ("Lyon office", 2, "Open", 55, "Network team"), ("Bilbao office", 2, "Open", 45, "Network team"),
    ("Seville office", 2, "Open", 40, "Network team"), ("Porto showroom", 3, "Open", 18, "Retail team"), ("Málaga showroom", 3, "Open", 14, "Retail team"),
    ("Vigo showroom", 3, "Open", 12, "Retail team"), ("Palma showroom", 3, "Open", 9, "Retail team"), ("Burgos depot", 3, "Closed", 0, "Warehouse IT"),
]
A, B, C, D, M = "Carrier A", "Carrier B", "Carrier C", "Carrier D", "Mobile E"
NET, VEN = "Network team", "Vendor manager"
# id, site, service, provider, last mile, entry, role, Mbps, SLA %, repair hours, monthly cost, credit %, contract end, notice days, renews itself, owner, last test
CIRCUITS = [
    ("MAD-01", 0, "Internet", A, A, "North façade", "Primary", 1000, 99.95, 4, 1450, 15, "2027-09-30", 90, "Yes", NET, ""),
    ("MAD-02", 0, "Internet", B, B, "South façade", "Backup", 1000, 99.9, 4, 1180, 15, "2027-11-30", 90, "Yes", NET, "2026-10-14"),
    ("MAD-03", 0, "Private WAN (MPLS)", C, C, "South façade", "Primary", 300, 99.9, 4, 1900, 20, "2028-01-31", 90, "Yes", NET, ""),
    ("GET-01", 1, "Internet", A, A, "Gate 1 duct", "Primary", 500, 99.9, 4, 980, 20, "2027-10-31", 90, "Yes", NET, ""),
    ("GET-02", 1, "Private WAN (MPLS)", B, A, "Gate 1 duct", "Backup", 200, 99.9, 4, 1240, 20, "2027-08-31", 90, "Yes", NET, "2026-05-20"),
    ("VLC-01", 2, "Private WAN (MPLS)", C, C, "Main street", "Primary", 100, 99.9, 4, 1120, 25, "2027-12-31", 90, "Yes", "Voice team", ""),
    ("VLC-02", 2, "Internet", B, B, "Car park", "Backup", 300, 99.5, 6, 520, 10, "2027-07-31", 60, "Yes", NET, "2026-09-23"),
    ("BCN-01", 3, "Internet", A, A, "Main street", "Primary", 500, 99.9, 4, 760, 15, "2027-09-30", 90, "Yes", NET, ""),
    ("BCN-02", 3, "Internet", C, C, "Back street", "Backup", 300, 99.5, 6, 430, 10, "2027-10-31", 60, "Yes", NET, "2026-10-07"),
    ("LIS-01", 4, "Internet", D, D, "Main street", "Primary", 100, 99.5, 6, 540, 10, "2027-06-30", 90, "Yes", NET, ""),
    ("LIS-02", 4, "Internet", A, A, "Courtyard", "Backup", 100, 99.5, 6, 390, 10, "2027-05-13", 90, "Yes", NET, "2026-09-30"),
    ("ZAZ-01", 5, "Internet", C, C, "Gate 2", "Primary", 300, 99.9, 4, 690, 20, "2027-10-31", 90, "Yes", NET, ""),
    ("ZAZ-02", 5, "4G/5G", M, M, "Roof", "Backup", 60, "", "", 65, "", "2027-08-31", 30, "Yes", NET, "2026-11-11"),
    ("MIL-01", 6, "Internet", D, "", "", "Primary", 200, 99.5, 6, 610, 15, "2027-04-05", 90, "Yes", NET, ""),
    ("MIL-02", 6, "Internet", B, "", "Courtyard", "Backup", 200, 99.5, 6, 420, 10, "2027-09-30", 60, "Yes", NET, "2026-10-21"),
    ("LYO-01", 7, "Internet", A, A, "Main street", "Primary", 200, 99.5, 6, 480, 10, "2027-08-31", 60, "Yes", NET, ""),
    ("BIO-01", 8, "Internet", C, C, "Main street", "Primary", 200, 99.5, 6, 410, 10, "2027-11-30", 60, "Yes", NET, ""),
    ("BIO-02", 8, "4G/5G", M, M, "Roof", "Backup", 100, "", "", 65, "", "2027-08-31", 30, "Yes", "", "2026-11-18"),
    ("SVQ-01", 9, "Internet", B, B, "Main street", "Primary", 200, 99.5, 4, 440, 25, "2026-11-30", 60, "No", NET, ""),
    ("SVQ-02", 9, "4G/5G", M, M, "Roof", "Backup", 100, "", "", 65, "", "2027-08-31", 30, "Yes", NET, "2026-03-12"),
    ("OPO-01", 10, "Internet", D, D, "Main street", "Primary", 100, 99, 8, 95, 10, "2027-10-31", 30, "Yes", "Retail team", ""),
    ("AGP-01", 11, "Internet", A, A, "Main street", "Primary", 100, 99, 8, 90, 10, "2027-09-30", 30, "Yes", "Retail team", ""),
    ("VGO-01", 12, "Internet", C, C, "Main street", "Primary", 100, 99, 8, 90, 10, "2027-09-30", 30, "Yes", "", ""),
    ("PMI-01", 13, "Internet", A, A, "Main street", "Primary", 100, 99, 8, 90, 10, "2027-09-30", 30, "Yes", "Retail team", ""),
    ("BUR-01", 14, "Internet", B, B, "Gate", "Primary", 100, 99.5, 6, 380, 10, "2027-07-31", 60, "Yes", NET, ""),
    ("BUR-02", 14, "Private WAN (MPLS)", C, C, "Gate", "Backup", 50, 99.5, 6, 470, 10, "2027-06-30", 90, "Yes", NET, ""),
]
# circuit, start, end, provider ticket, cause, planned
OUTAGES = [
    ("MAD-02", "2026-09-08 02:00", "2026-09-08 02:35", "B-771204", "Router restarted", "No"),
    ("SVQ-01", "2026-09-09 10:05", "2026-09-09 15:15", "B-771390", "Damaged fibre", "No"),
    ("ZAZ-01", "2026-09-11 13:00", "2026-09-11 14:30", "C-20418", "Power cut at the exchange", "No"),
    ("BCN-01", "2026-09-22 01:00", "2026-09-22 04:00", "A-558120", "Provider maintenance", "Yes"),
    ("SVQ-01", "2026-10-06 08:40", "2026-10-06 14:55", "B-774015", "Damaged fibre", "No"),
    ("VLC-01", "2026-10-14 09:20", "2026-10-14 12:05", "C-21377", "Faulty card at the provider", "No"),
    ("LYO-01", "2026-10-28 11:00", "2026-10-28 11:50", "", "", "No"),
    ("MIL-01", "2026-11-03 16:10", "2026-11-03 22:40", "D-90233", "Damaged fibre", "No"),
    ("OPO-01", "2026-11-12 17:20", "2026-11-12 18:00", "", "", "No"),
    ("GET-01", "2026-11-17 07:06", "2026-11-17 10:18", "A-563907", "Roadworks cut the duct", "No"),
    ("GET-02", "2026-11-17 07:06", "2026-11-17 10:41", "B-778846", "Roadworks cut the duct", "No"),
    ("SVQ-01", "2026-11-19 12:10", "2026-11-19 13:05", "B-779102", "Damaged fibre", "No"),
]
# circuit, 95th percentile in and out, Mbps
USAGE = [("MAD-01", 612, 288), ("MAD-02", 4, 2), ("MAD-03", 148, 131), ("GET-01", 176, 94), ("GET-02", 22, 19), ("VLC-01", 74, 91), ("VLC-02", 6, 3), ("BCN-01", 188, 72),
         ("BCN-02", 3, 1), ("LIS-01", 84, 31), ("LIS-02", 2, 1), ("ZAZ-01", 122, 64), ("ZAZ-02", 1, 1), ("MIL-01", 96, 35), ("MIL-02", 2, 1), ("LYO-01", 71, 22),
         ("BIO-01", 58, 19), ("BIO-02", 1, 1), ("SVQ-01", 54, 17), ("SVQ-02", 2, 1), ("OPO-01", 21, 6), ("AGP-01", 18, 5), ("VGO-01", 16, 4), ("PMI-01", 12, 3)]
# circuit, class, reserved Mbps, peak Mbps, drops %
QOS = [("MAD-03", "Voice", 40, 28, 0), ("MAD-03", "Business applications", 120, 88, 0.2), ("MAD-03", "Best effort", 140, 96, 1.6),
       ("GET-02", "Voice", 10, 4, 0), ("GET-02", "Business applications", 120, 18, 0), ("VLC-01", "Voice", 10, 16, 3.4), ("VLC-01", "Business applications", 40, 37, 0.4),
       ("VLC-01", "Best effort", 50, 49, 4.8)]
CLAIMS = [("ZAZ-01", "2026-09", "Credited")]
CONTACTS = [(A, "Level 1: NOC", "2026-11-04"), (A, "Level 2: account manager", "2026-11-04"), (B, "Level 1: NOC", "2026-03-10"), (B, "Level 2: account manager", "2025-10-02"),
            (C, "Level 1: NOC", "2026-10-15"), (C, "Level 2: account manager", "2026-10-15"), (D, "Level 1: NOC", "2026-09-21"), (M, "Level 1: business support", "2026-09-02")]
# what each provider says of the months with an outage; every other month it reports 100
REPORTED = {("MAD-02", "2026-09"): 99.92, ("SVQ-01", "2026-09"): 99.28, ("ZAZ-01", "2026-09"): 99.79, ("SVQ-01", "2026-10"): 99.62, ("VLC-01", "2026-10"): 99.95,
            ("LYO-01", "2026-10"): 100, ("MIL-01", "2026-11"): 99.1, ("GET-01", "2026-11"): 99.56, ("GET-02", "2026-11"): 99.5, ("SVQ-01", "2026-11"): 99.87}
SETTINGS = {"organisation": "Wide World Importers", "currency": "EUR", "review": "2026-12-24 09:00", "months": 3, "test_days": 180, "usage_amber": 80, "usage_red": 95,
            "drop_pct": 1.0, "repeated": 3, "report_gap": 0.05, "claim_days": 60, "notice_days": 60, "contact_days": 120,
            "holidays": ["2026-12-25", "2027-01-01", "2027-01-06"], "score_amber": 90, "score_red": 60, "previous_score": 30.8,
            "owners": {"network": NET, "vendor": VEN, "voice": "Voice team"}}


def _csv(path: Path, head: list[str], rows) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def write(folder: Path) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    _csv(folder / "sites.csv", ["Site", "Tier", "Status", "People", "Owner"], SITES)
    _csv(folder / "circuits.csv", ["Circuit", "Site", "Service", "Provider", "LastMile", "Entry", "Role", "Mbps", "SLA", "RepairHours", "MonthlyCost", "CreditPct",
                                   "ContractEnd", "NoticeDays", "AutoRenew", "Owner", "LastFailoverTest"],
         [(c[0], SITES[c[1]][0], *c[2:]) for c in CIRCUITS])
    _csv(folder / "outages.csv", ["Circuit", "Start", "End", "ProviderTicket", "Cause", "Planned"], OUTAGES)
    _csv(folder / "usage.csv", ["Circuit", "P95In", "P95Out"], USAGE)
    _csv(folder / "qos.csv", ["Circuit", "Class", "ReservedMbps", "PeakMbps", "DropPct"], QOS)
    _csv(folder / "provider-report.csv", ["Circuit", "Month", "Availability"],
         [(c[0], m, REPORTED.get((c[0], m), 100)) for m in ("2026-09", "2026-10", "2026-11") for c in CIRCUITS if c[8]])
    _csv(folder / "claims.csv", ["Circuit", "Month", "Status"], CLAIMS)
    _csv(folder / "contacts.csv", ["Provider", "Level", "LastConfirmed"], CONTACTS)
    (folder / "settings.json").write_text(json.dumps(SETTINGS, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
