"""The review. First whether each site has a real way out: both circuits down at once, one circuit only, two that share
the last mile or the way into the building, a failover nobody has tested, a backup too small for the busy hour. Then the
service received against the SLA: months below it, repairs over the time agreed, repeated outages, credits not claimed.
Then capacity and quality: lines that are full and QoS classes that drop. Then the contracts: notice dates, lines at
closed sites, owners and escalation contacts. Each finding has a severity, an owner and a due date; a score; decisions."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .model import Circuit, Data, Site, _norm, month_bounds, parse_d

AREAS = {"way": "Is there a real way out?", "service": "Service received", "capacity": "Capacity and quality", "contract": "Contracts and contacts"}
SEV = {"RED": 0, "AMBER": 1}


@dataclass
class Finding:
    code: str
    severity: str
    area: str
    subject: str
    text: str
    owner: str = ""
    due: datetime | None = None
    action: str = ""
    brief: str = ""


@dataclass
class Review:
    findings: list[Finding] = field(default_factory=list)
    circuits: list[dict] = field(default_factory=list)
    sites: list[dict] = field(default_factory=list)
    sla: list[dict] = field(default_factory=list)
    to_claim: list[dict] = field(default_factory=list)
    contracts: list[dict] = field(default_factory=list)
    providers: list[dict] = field(default_factory=list)
    decisions: list[dict] = field(default_factory=list)
    months: list[str] = field(default_factory=list)
    cut_off: list[tuple] = field(default_factory=list)
    score: float = 0.0
    status: str = "GREEN"
    clean: int = 0
    total: int = 0
    claimable: float = 0.0
    lost: float = 0.0
    idle_cost: float = 0.0


def pl(n: float, word: str, plural: str | None = None) -> str:
    return f"{n:g} {word if n == 1 else plural or word + 's'}"


def _list(xs, n: int = 6) -> str:
    xs = list(xs)
    return ", ".join(xs[:n]) + (f" and {len(xs) - n} more" if len(xs) > n else "")


def hm(minutes: float) -> str:
    m = int(round(minutes))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d} min" if m % 60 else f"{m // 60} h"


def merge(spans: list[tuple]) -> list[tuple]:
    """Overlapping outages of one circuit count once."""
    out: list[tuple] = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


def common(xs: list[tuple], ys: list[tuple]) -> list[tuple]:
    """The time both lists have in common."""
    out = [(max(a, c), min(b, e)) for a, b in xs for c, e in ys if max(a, c) < min(b, e)]
    return merge(out)


def full_months(when: datetime, n: int) -> list[str]:
    y, m, out = when.year, when.month, []
    for _ in range(n):
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        out.append(f"{y}-{m:02d}")
    return out[::-1]


def review(d: Data) -> Review:
    s, own = d.settings, d.settings.owners
    rv = Review(months=full_months(d.settings.review, int(d.settings.months)))
    now, today = s.review, s.review.date()
    off = {parse_d(x) for x in s.holidays}
    bad = defaultdict(set)
    site = {_norm(x.name): x for x in d.sites}
    lo, hi = month_bounds(rv.months[0])[0], month_bounds(rv.months[-1])[1]

    def st(c: Circuit) -> Site:
        return site.get(_norm(c.site)) or Site(c.site or "No site")

    def due(days: int, latest: date | None = None) -> datetime:
        x: date = today + timedelta(days=days)
        while x.weekday() >= 5 or x in off:
            x += timedelta(days=1)
        if latest and x > latest:
            x = latest
            while x > today and (x.weekday() >= 5 or x in off):
                x -= timedelta(days=1)
        return datetime.combine(x, time(17, 0))

    def add(code, sev, area, subject, text, owner, action, brief, circuits=(), days=None, latest=None):
        rv.findings.append(Finding(code, sev, area, subject, text, owner, due(days if days is not None else 5 if sev == "RED" else 20, latest), action, brief))
        for c in circuits:
            bad[c.id].add(code)

    def money(x: float) -> str:
        return f"{s.currency} {x:,.0f}"

    ids = {_norm(c.id): c for c in d.circuits}
    live = [c for c in d.circuits if not st(c).closed]
    outs = defaultdict(list)                   # the outages in the period, by circuit
    for o in d.outages:
        c = ids.get(_norm(o.circuit))
        end = o.end or now
        if c and o.start < hi and end > lo:
            outs[c.id].append((max(o.start, lo), min(end, hi), o))
    down = {k: merge([(a, b) for a, b, o in v]) for k, v in outs.items()}
    fault = {k: merge([(a, b) for a, b, o in v if not o.planned]) for k, v in outs.items()}
    here = defaultdict(list)
    for c in live:
        here[_norm(c.site)].append(c)

    # --- is there a real way out?
    order = sorted((x for x in d.sites if not x.closed), key=lambda x: (x.tier, x.name))
    alone: dict = {}
    for x in order:
        cs, k = here[_norm(x.name)], _norm(x.name)
        gone = down.get(cs[0].id, []) if cs else []
        for c in cs[1:]:
            gone = common(gone, down.get(c.id, []))
        alone[k] = gone
        if len(cs) > 1 and gone:
            a, b = max(gone, key=lambda g: g[1] - g[0])
            mins = sum((b - a).total_seconds() / 60 for a, b in gone)
            why = list(dict.fromkeys(o.cause for c in cs for p, q, o in outs[c.id] if p < b and q > a and o.cause))
            rv.cut_off.append((x.name, a, b))
            add("CUT-OFF", "RED", "way", x.name, f"{x.name} (tier {x.tier}): {pl(len(cs), 'circuit')}, all down at the same time on {a:%a %d %b} from {a:%H:%M} to "
                f"{b:%H:%M}" + (f", {hm(mins)} in all" if len(gone) > 1 else f" ({hm(mins)})") + (f": {'; '.join(why)}" if why else ""), own["network"],
                "Ask both providers for the cause in writing and for the route map of the circuits", f"{x.name}: every circuit down at once", cs, 5)
        if len(cs) < 2 and x.tier < 3:
            add("ONE-CIRCUIT", "RED" if x.tier == 1 else "AMBER", "way", x.name, f"{x.name} (tier {x.tier}): "
                + (f"one circuit only ({cs[0].id})" if cs else "no circuit in the list") + (f", {x.people:g} people" if x.people else ""), own["network"],
                "Add a second way out from another access network; 4G or 5G is enough to start", f"{x.name}: one circuit only", cs, 15 if x.tier == 1 else 30)
        if len(cs) > 1:
            same = []
            for name, get in (("last mile", lambda c: c.last_mile), ("way into the building", lambda c: c.entry)):
                vals = [_norm(get(c)) for c in cs]
                if all(vals) and len(set(vals)) == 1:
                    same.append(f"the same {name} ({get(cs[0])})")
            if same:
                many = len({_norm(c.provider) for c in cs})
                add("SAME-PATH", "RED" if x.tier == 1 else "AMBER", "way", x.name, f"{x.name} (tier {x.tier}): {' and '.join(c.id for c in cs)} share "
                    + " and ".join(same) + (f", although they are bought from {many} providers" if many > 1 else ""), own["network"],
                    "Move one of them to another access network and another way into the building", f"{x.name}: the circuits share their path", cs,
                    10 if x.tier == 1 else 30)
            elif x.tier < 3 and any(not c.last_mile or not c.entry for c in cs):
                blank = [c for c in cs if not c.last_mile or not c.entry]
                add("PATH-UNKNOWN", "AMBER", "way", x.name, f"{x.name} (tier {x.tier}): nobody knows the path of {' and '.join(c.id for c in blank)}, so nobody "
                    "knows whether the two are really separate", own["network"], "Ask the provider in writing who owns the last mile and where it enters the building",
                    f"{x.name}: path unknown", blank, 20)
            backs = [c for c in cs if c.role == "backup"]
            old = [c for c in backs if not c.tested or (today - c.tested).days > s.test_days]
            if old and x.tier < 3:
                add("NOT-TESTED", "AMBER", "way", x.name, f"{x.name} (tier {x.tier}): failover to {_list(c.id for c in old)} "
                    + (f"last tested on {old[0].tested:%d %b %Y}" if old[0].tested else "never tested"), own["network"],
                    "Test it in a planned window: unplug the main circuit and work on the backup for an hour", f"{x.name}: failover not tested", old, 20)
            busy = max((d.usage.get(_norm(c.id), 0) for c in cs if c.role == "primary"), default=0)
            small = [c for c in backs if c.mbps and busy > c.mbps]
            if small:
                add("SMALL-BACKUP", "AMBER", "way", x.name, f"{x.name} (tier {x.tier}): the busy hour needs {busy:g} Mbps and the backup gives {small[0].mbps:g}",
                    own["network"], "Agree what stops when the site runs on the backup (updates, cloud copies, guest Wi-Fi), or make it bigger",
                    f"{x.name}: backup too small", small, 30)

    # --- the service received
    missed = defaultdict(list)
    for c in d.circuits:
        for m in rv.months:
            a, b = month_bounds(m)
            mins = sum((y - x).total_seconds() / 60 for x, y in common(fault.get(c.id, []), [(a, b)]))
            avail = round(100 * (1 - mins / ((b - a).total_seconds() / 60)), 3)
            rep = d.reports.get((_norm(c.id), m))
            miss = c.sla is not None and avail < c.sla
            claim = d.claims.get((_norm(c.id), m), "")
            credit = round(c.cost * c.credit / 100, 2) if miss else 0.0
            last = b.date() + timedelta(days=s.claim_days - 1)
            rv.sla.append({"circuit": c.id, "site": c.site, "provider": c.provider, "month": m, "sla": c.sla, "measured": f"{avail:.3f}",
                           "reported": "" if rep is None else f"{rep:g}", "down_minutes": f"{mins:g}", "met": "" if c.sla is None else "no" if miss else "yes",
                           "credit": f"{credit:g}" if credit else "", "claim": claim})
            if miss:
                missed[c.id].append((m, avail, mins, rep, claim, credit, last))
    for c in sorted((ids[_norm(k)] for k in missed), key=lambda c: (st(c).tier, c.id)):
        ms = missed[c.id]
        add("SLA-MISSED", "RED" if st(c).tier == 1 else "AMBER", "service", c.id, f"{c.id} ({c.site}, {c.provider}): below its {c.sla:g} % in "
            + _list(f"{month_bounds(m)[0]:%B} ({av:.2f} %, {hm(mi)})" for m, av, mi, *_ in ms), own["vendor"],
            "Take it to the service review with the dates, and ask what the provider will change", f"{c.id}: SLA missed", [c], 10 if st(c).tier == 1 else 20)
    late = []
    for k, v in outs.items():
        c = ids[_norm(k)]
        for a, b, o in v:
            h = ((o.end or now) - o.start).total_seconds() / 3600
            if not o.planned and c.repair and h > c.repair:
                late.append((c, o, h))
    if late:
        late.sort(key=lambda x: -(x[2] - x[0].repair))
        add("LATE-REPAIR", "AMBER", "service", "Repairs", f"{pl(len(late), 'repair')} over the time in the contract: "
            + _list(f"{c.id} on {o.start:%d %b} ({hm(h * 60)}, agreed {c.repair:g} h)" for c, o, h in late), own["vendor"],
            "Ask why nobody escalated at half the time, and add the hour to escalate to the contact sheet", f"{pl(len(late), 'late repair')}",
            {c.id: c for c, _, _ in late}.values(), 20)
    for c in sorted(live, key=lambda c: (st(c).tier, c.id)):
        n = [o for _, _, o in outs[c.id] if not o.planned]
        if len(n) >= s.repeated:
            add("REPEATED", "AMBER", "service", c.id, f"{c.id} ({c.site}, {c.provider}): {pl(len(n), 'outage')} in {pl(len(rv.months), 'month')}: "
                + _list(f"{o.start:%d %b}" + (f" {o.cause.lower()}" if o.cause else "") for o in n), own["vendor"],
                "One conversation with the account manager about the cause, not another ticket", f"{c.id}: {pl(len(n), 'outage')}", [c], 15)
    silent = [(ids[_norm(k)], o) for k, v in outs.items() for _, _, o in v if not o.planned and not o.ticket]
    if silent:
        add("NO-TICKET", "AMBER", "service", "Outages", f"{pl(len(silent), 'outage')} with no provider ticket, so there is nothing to claim with: "
            + _list(f"{c.id} on {o.start:%d %b}" for c, o in silent), own["network"], "Open a ticket for every outage, even when the line comes back by itself",
            f"{pl(len(silent), 'outage')} with no ticket", {c.id: c for c, _ in silent}.values(), 15)
    gap = [(ids[_norm(k)], m, av, rep) for k, ms in missed.items() for m, av, _, rep, *_ in ms if rep is not None and rep - av > s.report_gap]
    if gap:
        add("REPORT-DIFFERS", "AMBER", "service", "Provider reports", f"{pl(len(gap), 'month')} where the provider reports more than we measured: "
            + _list(f"{c.id} {month_bounds(m)[0]:%b} ({rep:g} % against {av:.2f} %)" for c, m, av, rep in gap), own["vendor"],
            "Send the start and end times and the ticket numbers, and ask for the corrected report", f"{pl(len(gap), 'report')} to correct",
            {c.id: c for c, *_ in gap}.values(), 15)
    owed = [(ids[_norm(k)], m, cr, last) for k, ms in missed.items() for m, _, _, _, cl, cr, last in ms if cr and not cl]
    openc = sorted([x for x in owed if x[3] >= today], key=lambda x: (x[3], x[0].id))
    past = [x for x in owed if x[3] < today]
    rv.claimable, rv.lost = sum(x[2] for x in openc), sum(x[2] for x in past)
    for c, m, cr, last in openc:
        rv.to_claim.append({"circuit": c.id, "site": c.site, "provider": c.provider, "month": m, "credit": f"{cr:g}", "claim_by": f"{last:%Y-%m-%d}",
                            "tickets": " ".join(o.ticket for a, b, o in outs[c.id] if o.ticket and not o.planned and f"{a:%Y-%m}" <= m <= f"{b:%Y-%m}")})
    if owed:
        bits = ([f"{money(rv.claimable)} still to claim: " + _list(f"{c.id} {month_bounds(m)[0]:%b} (by {last:%d %b})" for c, m, _, last in openc)] if openc else [])
        bits += [f"{money(rv.lost)} too late: " + _list(f"{c.id} {month_bounds(m)[0]:%b}" for c, m, *_ in past)] if past else []
        add("NOT-CLAIMED", "AMBER", "service", "Credits", f"{pl(len(owed), 'month')} below the SLA and nobody claimed the credit. " + ". ".join(bits), own["vendor"],
            "Send the claims in to-claim.csv, with the outage times and the ticket numbers", f"{money(rv.claimable)} to claim", {c.id: c for c, *_ in owed}.values(),
            10, openc[0][3] if openc else None)

    # --- capacity and quality
    pct = {c.id: round(100 * d.usage[_norm(c.id)] / c.mbps, 1) for c in live if _norm(c.id) in d.usage and c.mbps}
    for c in sorted((c for c in live if pct.get(c.id, 0) > s.usage_amber), key=lambda c: -pct[c.id]):
        red = pct[c.id] > s.usage_red
        add("NEARLY-FULL", "RED" if red else "AMBER", "capacity", c.id, f"{c.id} ({c.site}): {d.usage[_norm(c.id)]:g} of {c.mbps:g} Mbps in the busy hour "
            f"({pct[c.id]:g} %)", own["network"], "Look at what fills it before you buy more: updates, cloud copies and cameras usually can move to the night",
            f"{c.id}: {pct[c.id]:g} % full", [c], 10 if red else 30)
    for r in d.qos:
        c = ids.get(_norm(r["circuit"]))
        if not c or st(c).closed or any(w in _norm(r["class"]) for w in ("default", "best effort", "scavenger")) or r["drop"] <= s.drop_pct:
            continue
        voice = "voice" in _norm(r["class"]) or "voz" in _norm(r["class"])
        more = r["reserved"] and r["peak"] and r["peak"] > r["reserved"]
        add("QOS-DROPS", "RED" if voice and st(c).tier == 1 else "AMBER", "capacity", c.id, f"{c.id} ({c.site}): the {r['class'].lower()} class drops {r['drop']:g} % at its peak"
            + (f", it needs {r['peak']:g} Mbps and has {r['reserved']:g} reserved" if more else ""), own["voice"] if voice else own["network"],
            "Reserve what the peak needs on both ends, and ask the provider to confirm it keeps the marking" if more else
            "Check that the marking survives the provider's network, on both ends", f"{c.id}: {r['class'].lower()} dropped", [c], 5 if voice else 20)

    # --- contracts and contacts
    for c in sorted(live, key=lambda c: c.last_call or date.max):
        if not c.end:
            continue
        left = (c.last_call - today).days
        if c.end < today:
            add("OUT-OF-CONTRACT", "AMBER", "contract", c.id, f"{c.id} ({c.site}, {c.provider}): the contract ended on {c.end:%d %b %Y} and the line is still paid, "
                f"{money(c.cost)} a month", own["vendor"], "Ask for a price today: out of contract there is no SLA to rely on and the price is the old one",
                f"{c.id}: out of contract", [c], 15)
        elif c.renews and 0 <= left <= s.notice_days:
            red = left <= 15
            add("NOTICE-SOON", "RED" if red else "AMBER", "contract", c.id, f"{c.id} ({c.site}, {c.provider}): renews by itself on {c.end:%d %b %Y}, and the last day "
                f"to give notice is {c.last_call:%a %d %b %Y} ({pl(left, 'day')} left), {money(c.cost)} a month", own["vendor"],
                "Decide: renew with a new price, change provider or let it go", f"{c.id}: notice by {c.last_call:%d %b}", [c], 5 if red else 20, c.last_call)
    idle = [c for c in d.circuits if st(c).closed]
    rv.idle_cost = sum(c.cost for c in idle)
    if idle:
        add("CLOSED-SITE", "AMBER", "contract", "Closed sites", f"{pl(len(idle), 'circuit')} still paid at closed sites, {money(rv.idle_cost)} a month: "
            + _list(f"{c.id} ({c.site})" + (f", until {c.end:%d %b %Y}" if c.end and c.end > today else "") for c in idle), own["vendor"],
            "Cancel them, or ask to move the contract to another site", f"{pl(len(idle), 'circuit')} at closed sites", idle, 10)
    nobody = [c for c in live if not c.owner]
    if nobody:
        add("NO-OWNER", "AMBER", "contract", "Circuits", f"{pl(len(nobody), 'circuit')} with no owner: " + _list(f"{c.id} ({c.site})" for c in nobody), own["vendor"],
            "Name one: who approves the invoice is a good place to start", f"{pl(len(nobody), 'circuit')} with no owner", nobody, 15)
    using = {_norm(c.provider): c.provider for c in live if c.provider}
    last_seen = {}
    for r in d.contacts:
        k = _norm(r["provider"])
        t = r["confirmed"] or date.min
        last_seen[k] = min(last_seen.get(k, t), t)
    stale = [(p, last_seen.get(k)) for k, p in sorted(using.items()) if d.contacts and (k not in last_seen or (today - last_seen[k]).days > s.contact_days)]
    if stale:
        add("OLD-CONTACTS", "AMBER", "contract", "Escalation", f"{pl(len(stale), 'provider')} with an escalation list nobody has confirmed in {s.contact_days} days: "
            + _list(p + (f" ({t:%b %Y})" if t and t != date.min else " (none)") for p, t in stale), own["vendor"],
            "Send the list to the account manager and ask for the names and phones of today", f"{pl(len(stale), 'escalation list')} to confirm", (), 15)

    # --- tables
    for c in sorted(d.circuits, key=lambda c: (st(c).tier, c.site, c.role != "primary", c.id)):
        fs_ = fault.get(c.id, [])
        rv.circuits.append({"circuit": c.id, "site": c.site, "tier": st(c).tier, "service": c.service, "provider": c.provider, "last_mile": c.last_mile, "entry": c.entry,
                            "role": c.role, "mbps": c.mbps, "busy_pct": pct.get(c.id), "sla": c.sla, "outages": sum(1 for _, _, o in outs[c.id] if not o.planned),
                            "down_minutes": f"{sum((b - a).total_seconds() / 60 for a, b in fs_):g}", "months_missed": len(missed.get(c.id, [])),
                            "monthly_cost": f"{c.cost:g}", "contract_end": f"{c.end:%Y-%m-%d}" if c.end else "", "owner": c.owner,
                            "findings": " ".join(sorted(bad[c.id]))})
    for x in order:
        cs = here[_norm(x.name)]
        codes = {f.code for f in rv.findings if f.area == "way" and f.subject == x.name}
        real = "no" if codes & {"ONE-CIRCUIT", "SAME-PATH", "CUT-OFF"} else "unknown" if "PATH-UNKNOWN" in codes else "yes" if len(cs) > 1 else ""
        rv.sites.append({"site": x.name, "tier": x.tier, "people": "" if x.people is None else f"{x.people:g}", "circuits": len(cs),
                         "providers": len({_norm(c.provider) for c in cs}), "real_backup": real,
                         "last_test": max((f"{c.tested:%Y-%m-%d}" for c in cs if c.role == "backup" and c.tested), default=""),
                         "minutes_cut_off": f"{sum((b - a).total_seconds() / 60 for a, b in alone[_norm(x.name)]):g}", "monthly_cost": f"{sum(c.cost for c in cs):g}",
                         "to_fix": sum(1 for c in cs if bad[c.id])})
    for c in sorted((c for c in d.circuits if c.end), key=lambda c: c.last_call):
        rv.contracts.append({"notice_by": f"{c.last_call:%Y-%m-%d}", "circuit": c.id, "site": c.site, "provider": c.provider, "contract_end": f"{c.end:%Y-%m-%d}",
                             "renews_itself": "yes" if c.renews else "no", "monthly_cost": f"{c.cost:g}", "owner": c.owner,
                             "months_missed": len(missed.get(c.id, []))})
    for k in sorted({_norm(c.provider) for c in d.circuits if c.provider}):
        cs = [c for c in d.circuits if _norm(c.provider) == k]
        os_ = [(c, o) for c in cs for _, _, o in outs[c.id] if not o.planned]
        hrs = [((o.end or now) - o.start).total_seconds() / 3600 for _, o in os_]
        rows = [r for r in rv.sla if _norm(r["provider"]) == k and r["met"]]
        rv.providers.append({"provider": cs[0].provider, "circuits": len(cs), "monthly_cost": f"{sum(c.cost for c in cs):g}", "outages": len(os_),
                             "down_minutes": f"{sum(float(r['down_minutes']) for r in rows):g}", "avg_repair_hours": f"{sum(hrs) / len(hrs):.1f}" if hrs else "",
                             "late_repairs": sum(1 for c, _, _ in late if _norm(c.provider) == k),
                             "months_met": f"{sum(1 for r in rows if r['met'] == 'yes')} of {len(rows)}",
                             "months_met_pct": round(100 * sum(1 for r in rows if r["met"] == "yes") / len(rows), 1) if rows else None})

    rv.total = len(d.circuits)
    rv.clean = sum(1 for c in d.circuits if not bad[c.id])
    rv.score = round(100 * rv.clean / rv.total, 1) if rv.total else 100.0

    def fs(*codes):
        return [f for f in rv.findings if f.code in codes]

    def dec(t, found, owner_, days_, latest=None):
        if found:
            rv.decisions.append({"decision": t, "detail": "; ".join(dict.fromkeys(f.brief for f in found)), "owner": owner_, "due": due(days_, latest)})
    dec("Give the critical sites a second way out that is really separate", [f for f in fs("CUT-OFF", "ONE-CIRCUIT", "SAME-PATH") if f.severity == "RED"], own["network"], 15)
    dec("Fix the voice and the lines that are full", fs("QOS-DROPS", "NEARLY-FULL"), own["network"], 10)
    dec("Send the claims before the date passes", fs("NOT-CLAIMED"), own["vendor"], 5, openc[0][3] if openc else None)
    dec("Decide the contracts before they decide for you", fs("NOTICE-SOON", "OUT-OF-CONTRACT", "CLOSED-SITE"), own["vendor"], 5)
    dec("Take the SLA to the service review", fs("SLA-MISSED", "LATE-REPAIR", "REPEATED", "REPORT-DIFFERS"), own["vendor"], 20)
    dec("Know the paths and test the failovers", fs("PATH-UNKNOWN", "NOT-TESTED", "SMALL-BACKUP") + [f for f in fs("ONE-CIRCUIT", "SAME-PATH") if f.severity != "RED"],
        own["network"], 30)

    red = any(f.severity == "RED" for f in rv.findings)
    rv.status = "RED" if red or rv.score < s.score_red else "AMBER" if rv.findings or rv.score < s.score_amber else "GREEN"
    rv.findings.sort(key=lambda f: (SEV[f.severity], list(AREAS).index(f.area)))
    return rv


def summary(d: Data, rv: Review) -> dict:
    s = d.settings
    f = [x.code for x in rv.findings]
    met = [r for r in rv.sla if r["met"]]
    return {"status": rv.status, "score": rv.score, "previous": s.previous_score, "items": rv.total, "clean": rv.clean, "sites": len(rv.sites),
            "tier1": sum(1 for x in rv.sites if x["tier"] == 1), "providers": len(rv.providers), "cost": sum(c.cost for c in d.circuits),
            "real": sum(1 for x in rv.sites if x["real_backup"] == "yes"), "cut_off": f.count("CUT-OFF"),
            "outages": sum(r["outages"] for r in rv.circuits), "missed": sum(1 for r in met if r["met"] == "no"), "months": len(met),
            "missed_circuits": f.count("SLA-MISSED"), "claimable": rv.claimable, "lost": rv.lost, "idle": rv.idle_cost,
            "red": sum(1 for x in rv.findings if x.severity == "RED"), "amber": sum(1 for x in rv.findings if x.severity == "AMBER"),
            "decisions": len(rv.decisions)}
