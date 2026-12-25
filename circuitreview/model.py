"""Loading: every circuit with its site, provider, last mile, SLA and contract (circuits.csv); the sites with their tier
(sites.csv); the outages (outages.csv); the busy-hour traffic (usage.csv); the QoS classes (qos.csv); what each provider
reports (provider-report.csv); the credits already claimed (claims.csv); and the escalation contacts (contacts.csv).
Forgiving column names. circuits.csv is required."""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

CIRCUIT_ALIASES = {"id": ["Circuit", "CircuitID", "Circuit ID", "ID", "Reference"], "site": ["Site", "Office", "Location"],
                   "service": ["Service", "Type", "Technology"], "provider": ["Provider", "Carrier", "Operator", "Vendor"],
                   "last_mile": ["LastMile", "Last mile", "AccessProvider", "Access"], "entry": ["Entry", "BuildingEntry", "Building entry", "Route"],
                   "role": ["Role", "Use"], "mbps": ["Mbps", "Bandwidth", "Speed"], "sla": ["SLA", "Availability", "SLAPct"],
                   "repair": ["RepairHours", "Repair hours", "MTTR", "TimeToRepair"], "cost": ["MonthlyCost", "Monthly cost", "Cost", "Fee"],
                   "credit": ["CreditPct", "Credit", "Penalty"], "end": ["ContractEnd", "Contract end", "EndDate", "Expires"],
                   "notice": ["NoticeDays", "Notice days", "Notice"], "renews": ["AutoRenew", "Auto renew", "RenewsAutomatically"],
                   "owner": ["Owner", "Responsible"], "tested": ["LastFailoverTest", "Last failover test", "LastTest"]}
SITE_ALIASES = {"name": ["Site", "Name", "Office", "Location"], "tier": ["Tier", "Criticality", "Priority"], "status": ["Status", "State"],
                "people": ["People", "Users", "Headcount"], "owner": ["Owner", "SiteOwner", "Contact"]}
OUTAGE_ALIASES = {"circuit": ["Circuit", "CircuitID", "Circuit ID", "ID"], "start": ["Start", "Started", "Down", "From"], "end": ["End", "Ended", "Up", "To"],
                  "ticket": ["ProviderTicket", "Provider ticket", "Ticket", "Reference"], "cause": ["Cause", "Reason", "RootCause"],
                  "planned": ["Planned", "Maintenance", "Scheduled"]}
USAGE_ALIASES = {"circuit": ["Circuit", "CircuitID", "ID"], "in": ["P95In", "P95 in", "In"], "out": ["P95Out", "P95 out", "Out"]}
QOS_ALIASES = {"circuit": ["Circuit", "CircuitID", "ID"], "class": ["Class", "ClassName", "Queue"], "reserved": ["ReservedMbps", "Reserved", "Bandwidth"],
               "peak": ["PeakMbps", "Peak", "Offered"], "drop": ["DropPct", "Drops", "Drop"]}
REPORT_ALIASES = {"circuit": ["Circuit", "CircuitID", "ID"], "month": ["Month", "Period"], "availability": ["Availability", "Reported", "AvailabilityPct"]}
CLAIM_ALIASES = {"circuit": ["Circuit", "CircuitID", "ID"], "month": ["Month", "Period"], "status": ["Status", "State"]}
CONTACT_ALIASES = {"provider": ["Provider", "Carrier", "Operator"], "level": ["Level", "Escalation"], "confirmed": ["LastConfirmed", "Last confirmed", "Checked"]}
FILES = {"circuits.csv": "Circuits", "sites.csv": "Sites", "outages.csv": "Outages", "usage.csv": "Traffic", "qos.csv": "QoS classes",
         "provider-report.csv": "Provider reports", "claims.csv": "Claims", "contacts.csv": "Escalation contacts"}


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def yes(v) -> bool:
    return _norm(v) in {"yes", "y", "true", "1", "x", "si"}


def parse_dt(v) -> datetime | None:
    s = str(v or "").strip().replace("Z", "")
    if "." in s and ":" in s:
        s = s.split(".")[0]
    s = re.sub(r"[+-]\d\d:?\d\d$", "", s) if "T" in s else s
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d",
                "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def parse_d(v) -> date | None:
    x = parse_dt(v)
    return x.date() if x else None


def num(v) -> float | None:
    s = re.sub(r"[^\d.,-]", "", str(v or ""))
    if "," in s:
        s = s.replace(",", "") if "." in s else s.replace(",", ".")
    try:
        return float(s) if s else None
    except ValueError:
        return None


def month(v) -> str:
    """2026-10, 10/2026 or a full date, as 2026-10."""
    s = str(v or "").strip()
    m = re.fullmatch(r"(\d{4})-(\d{1,2})", s) or None
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}"
    m = re.fullmatch(r"(\d{1,2})/(\d{4})", s)
    if m:
        return f"{m.group(2)}-{int(m.group(1)):02d}"
    d = parse_d(s)
    return f"{d:%Y-%m}" if d else ""


def role(v) -> str:
    n = _norm(v)
    return "backup" if any(w in n for w in ("backup", "secondary", "standby", "respaldo", "failover")) else "primary"


def closed(v) -> bool:
    return any(w in _norm(v) for w in ("closed", "cerrad", "vacated", "inactive"))


def month_bounds(m: str) -> tuple[datetime, datetime]:
    y, k = (int(x) for x in m.split("-"))
    return datetime(y, k, 1), datetime(y + k // 12, k % 12 + 1, 1)


@dataclass
class Circuit:
    id: str
    site: str = ""
    service: str = ""
    provider: str = ""
    last_mile: str = ""
    entry: str = ""
    role: str = "primary"
    mbps: float | None = None
    sla: float | None = None
    repair: float | None = None
    cost: float = 0.0
    credit: float = 0.0
    end: date | None = None
    notice: int = 0
    renews: bool = False
    owner: str = ""
    tested: date | None = None

    @property
    def last_call(self) -> date | None:
        """The last day to give notice."""
        return self.end - timedelta(days=self.notice) if self.end else None


@dataclass
class Site:
    name: str
    tier: int = 3
    closed: bool = False
    people: float | None = None
    owner: str = ""


@dataclass
class Outage:
    circuit: str
    start: datetime
    end: datetime | None = None
    ticket: str = ""
    cause: str = ""
    planned: bool = False


@dataclass
class Settings:
    organisation: str = "Our organisation"
    currency: str = "EUR"
    review: datetime = field(default_factory=lambda: datetime.now().replace(second=0, microsecond=0))
    months: int = 3                           # full calendar months looked at, before the month of the review
    test_days: int = 180                      # a failover is tested this often
    usage_amber: float = 80.0                 # busy-hour traffic, % of the line
    usage_red: float = 95.0
    drop_pct: float = 1.0                     # drops in a class that is not best effort
    repeated: int = 3                         # outages of one circuit in the period
    report_gap: float = 0.05                  # points between our measure and the provider's
    claim_days: int = 60                      # days after the end of the month to claim the credit
    notice_days: int = 60                     # contracts whose last day to give notice is this close
    contact_days: int = 120                   # escalation contacts are confirmed this often
    holidays: list = field(default_factory=list)
    score_amber: float = 90.0
    score_red: float = 60.0
    previous_score: float | None = None
    owners: dict = field(default_factory=lambda: {"network": "Network team", "vendor": "Vendor manager", "voice": "Voice team"})


@dataclass
class Data:
    circuits: list[Circuit]
    sites: list[Site] = field(default_factory=list)
    outages: list[Outage] = field(default_factory=list)
    usage: dict = field(default_factory=dict)
    qos: list[dict] = field(default_factory=list)
    reports: dict = field(default_factory=dict)
    claims: dict = field(default_factory=dict)
    contacts: list[dict] = field(default_factory=list)
    settings: Settings = field(default_factory=Settings)
    files: dict = field(default_factory=dict)


def _rows(path: Path, aliases: dict) -> list[dict]:
    """The rows with our own column names."""
    raw = path.read_bytes()
    text = raw.decode("utf-16") if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else raw.decode("utf-8-sig")
    lines = [ln for ln in text.splitlines() if not ln.startswith("#TYPE")]
    head = lines[0] if lines else ""
    rows = list(csv.DictReader(lines, delimiter="," if head.count(",") >= head.count(";") else ";"))
    lower = {_norm(f): f for f in (rows[0] if rows else {}) if f}
    pick = {k: next((lower[_norm(n)] for n in names if _norm(n) in lower), None) for k, names in aliases.items()}
    return [{k: str(r.get(col) or "").strip() if col else "" for k, col in pick.items()} for r in rows]


def _settings(path: Path) -> Settings:
    s = Settings()
    if not path.exists():
        return s
    for k, v in json.loads(path.read_text(encoding="utf-8")).items():
        if k == "review":
            s.review = parse_dt(v) or s.review
        elif k == "owners" and isinstance(v, dict):
            s.owners.update(v)
        elif hasattr(s, k):
            setattr(s, k, v)
    return s


def _tier(v) -> int:
    m = re.search(r"[1-3]", str(v or ""))
    if m:
        return int(m.group())
    n = _norm(v)
    return 1 if "crit" in n else 2 if n in {"high", "important"} else 3


def load(folder: Path) -> Data:
    folder = Path(folder)
    if not (folder / "circuits.csv").exists():
        raise FileNotFoundError(f"{folder / 'circuits.csv'} not found: see docs/data-format.md")
    d = Data(circuits=[], settings=_settings(folder / "settings.json"))

    def read(name, aliases, *need):
        if not (folder / name).exists():
            return []
        rows = [r for r in _rows(folder / name, aliases) if all(r[k] for k in need)]
        d.files[name] = len(rows)
        return rows
    for r in read("circuits.csv", CIRCUIT_ALIASES, "id"):
        d.circuits.append(Circuit(r["id"], r["site"], r["service"], r["provider"], r["last_mile"], r["entry"], role(r["role"]), num(r["mbps"]), num(r["sla"]),
                                  num(r["repair"]), num(r["cost"]) or 0.0, num(r["credit"]) or 0.0, parse_d(r["end"]), int(num(r["notice"]) or 0),
                                  yes(r["renews"]), r["owner"], parse_d(r["tested"])))
    d.sites = [Site(r["name"], _tier(r["tier"]), closed(r["status"]), num(r["people"]), r["owner"]) for r in read("sites.csv", SITE_ALIASES, "name")]
    for r in read("outages.csv", OUTAGE_ALIASES, "circuit", "start"):
        t = parse_dt(r["start"])
        if t:
            d.outages.append(Outage(r["circuit"], t, parse_dt(r["end"]), r["ticket"], r["cause"], yes(r["planned"])))
    d.usage = {_norm(r["circuit"]): max(num(r["in"]) or 0.0, num(r["out"]) or 0.0) for r in read("usage.csv", USAGE_ALIASES, "circuit")}
    d.qos = [{"circuit": r["circuit"], "class": r["class"], "reserved": num(r["reserved"]), "peak": num(r["peak"]), "drop": num(r["drop"]) or 0.0}
             for r in read("qos.csv", QOS_ALIASES, "circuit", "class")]
    d.reports = {(_norm(r["circuit"]), month(r["month"])): num(r["availability"]) for r in read("provider-report.csv", REPORT_ALIASES, "circuit", "month")}
    d.claims = {(_norm(r["circuit"]), month(r["month"])): r["status"] or "claimed" for r in read("claims.csv", CLAIM_ALIASES, "circuit", "month")}
    d.contacts = [{"provider": r["provider"], "level": r["level"], "confirmed": parse_d(r["confirmed"])} for r in read("contacts.csv", CONTACT_ALIASES, "provider")]
    return d
