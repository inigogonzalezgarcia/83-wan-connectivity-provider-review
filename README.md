# WAN & Connectivity Provider Review

The question for the monthly review of the lines: if the main circuit of a site goes down this morning, is there really
another way out, and are we getting the service we pay for? It reads every circuit with its provider, last mile, SLA and
contract, the outages and the traffic measured by monitoring, the QoS counters, what each provider reports and the
credits already claimed, and puts together:

- **Is there a real way out?** Sites cut off because every circuit went down at once, critical sites with one circuit, two providers over the same last mile or the same duct, failovers nobody has tested and backups too small for the busy hour.
- **Service received:** months below the SLA, repairs over the time agreed, circuits that keep failing, outages with no ticket, provider reports that do not match, and credits nobody has claimed, with the last day to do it.
- **Capacity and quality:** lines that are full in the busy hour, and QoS classes that drop, voice first.
- **Contracts and contacts:** contracts about to renew by themselves, lines out of contract, circuits still paid at closed sites, circuits with no owner and escalation lists nobody has confirmed.

Every finding has an owner and a due date, the share of circuits with nothing to fix is the **score**, the choices
become **decisions**, `to-claim.csv` is the list of credits to ask for, `contracts.csv` puts the notice dates in order,
and `circuit-pack.md` is the page for the service review.

Python 3.10+, standard library only. It runs with fictional demo data out of the box. A read-only exporter reads the
outages and the traffic from Zabbix ([docs/zabbix-export.md](docs/zabbix-export.md)), and
[docs/provider-questions.md](docs/provider-questions.md) has the questions to ask a provider before you sign and after
an outage.

It sits next to [23-it-vendor-contract-tracker](https://github.com/inigogonzalezgarcia/23-it-vendor-contract-tracker),
for the rest of the IT contracts, [47-multi-site-it-scorecard](https://github.com/inigogonzalezgarcia/47-multi-site-it-scorecard),
for everything else that happens in each office, and
[45-network-config-compliance](https://github.com/inigogonzalezgarcia/45-network-config-compliance), for the routers and
switches at the end of these lines.

![Report generated from the demo data](docs/report.webp)

## Why

A backup circuit is a line on an invoice until the day it is needed. The review usually finds the same things:

- two circuits from two providers that share the same duct, because one provider rents the last mile from the other;
- a failover that worked on the day it was installed and has not been tested since;
- an SLA missed in October, and a credit nobody asked for before the date passed;
- a contract that renewed by itself for another year, at the old price;
- a circuit still paid at a site that closed in the spring.

The review reads all of it together, and turns it into a short list of decisions. The limits are in `settings.json`; the
rules are in `circuitreview/checks.py`.

## What it checks

| Area | Code | Finding | Severity |
|---|---|---|---|
| Is there a real way out? | CUT-OFF | Every circuit of the site was down at the same time | RED |
| Is there a real way out? | ONE-CIRCUIT | A tier 1 or 2 site with one circuit, or none | RED for tier 1 |
| Is there a real way out? | SAME-PATH | The circuits share the last mile or the way into the building | RED for tier 1 |
| Is there a real way out? | PATH-UNKNOWN | Nobody knows the last mile or the entry of one of them | AMBER |
| Is there a real way out? | NOT-TESTED | The failover has not been tested in 180 days | AMBER |
| Is there a real way out? | SMALL-BACKUP | The backup gives less than the busy hour needs | AMBER |
| Service received | SLA-MISSED | A month below the availability in the contract | RED for tier 1 |
| Service received | LATE-REPAIR | Repairs over the time in the contract | AMBER |
| Service received | REPEATED | 3 outages of the same circuit in the period | AMBER |
| Service received | NO-TICKET | An outage with no provider ticket | AMBER |
| Service received | REPORT-DIFFERS | The provider reports more than we measured | AMBER |
| Service received | NOT-CLAIMED | A credit nobody has claimed, with the last day to do it | AMBER |
| Capacity and quality | NEARLY-FULL | Over 80 % of the line in the busy hour | RED over 95 % |
| Capacity and quality | QOS-DROPS | A class that is not best effort drops more than 1 % | RED for voice at tier 1 |
| Contracts and contacts | NOTICE-SOON | It renews by itself, and the last day to give notice is near | RED at 15 days |
| Contracts and contacts | OUT-OF-CONTRACT | The contract has ended and the line is still paid | AMBER |
| Contracts and contacts | CLOSED-SITE | Circuits still paid at closed sites | AMBER |
| Contracts and contacts | NO-OWNER | No owner | AMBER |
| Contracts and contacts | OLD-CONTACTS | An escalation list nobody has confirmed in 120 days | AMBER |

The limits are this tool's example of an organisation's own, not a standard, and the contract decides how availability
and credits are really counted. [docs/data-format.md](docs/data-format.md) has every rule, column and setting.

## Outputs

| File | What |
|---|---|
| `report.html` | Score with its trend, tiles, decisions, every finding by area, the providers, the sites and the circuits to act on |
| `circuit-pack.md` | One page for the service review: result, decisions, findings, what to claim, providers, sites, headlines |
| `circuits.csv` | Every circuit with its line, busy hour, outages, minutes down, contract and findings |
| `sites.csv` | Each site with its circuits, whether the backup is real, the last failover test and the minutes cut off |
| `sla.csv` | Each circuit month by month: agreed, measured, reported, minutes down, credit and claim |
| `to-claim.csv` | The credits to ask for, with the last day, the amount and the ticket numbers |
| `contracts.csv` | Every contract in the order of its last day to give notice |
| `providers.csv` | Each provider: circuits, cost, outages, minutes down, average repair, late repairs, months within the SLA |
| `findings.csv`, `actions.csv` | Every finding with severity, owner and due date; the same as actions with a reference and a done column |

## Try it

```bash
git clone https://github.com/inigogonzalezgarcia/83-wan-connectivity-provider-review.git
cd 83-wan-connectivity-provider-review
python -m circuitreview demo
```

Open `output/report.html` and `output/circuit-pack.md`.

### The demo data

The demo is a made-up importer of home and garden goods, Wide World Importers, with its head office in Madrid,
warehouses in Getafe and Zaragoza, a contact centre in Valencia and offices and showrooms in Spain, Portugal, France and
Italy. It reviews its circuits on Thursday 24 December 2026 at 09:00, with the service from September to November: 26
circuits from five carriers, 14 open sites (three of them tier 1) and EUR 14,970 a month.

Everything is fictional: the company, the carriers, the prices and the figures. The problems are placed on purpose:

- **Getafe warehouse:** two circuits from two carriers, and both use the last mile of the first one through the same duct. On Tuesday 17 November roadworks cut the duct, and the warehouse had no network for 3 hours and 12 minutes.
- **Valencia contact centre:** the voice class drops 3.4 % at its peak, because it needs 16 Mbps and has 10 reserved, on a line 91 % full.
- **Credits:** EUR 925.50 still to claim, EUR 390 of them before 30 December, and EUR 110 lost because the date passed.
- **Contracts:** Milan renews by itself unless somebody gives notice by 5 January; Seville is out of contract; two circuits, EUR 850 a month, are still paid at a depot that has closed.
- **Seville:** the same fibre damaged three times in three months, two of the repairs over the time agreed.

The result: **RED**; 9 of 26 circuits (34.6 %) with nothing to fix, 3.8 points up on the last review; seven of 14 sites
with a real backup, 11 outages, 7 of 69 circuit-months below the SLA, 7 red and 20 amber findings and 6 decisions.

## Use it with your own data

1. Export the outages and the traffic (read-only):
   ```bash
   export ZABBIX_URL=https://zabbix.example.com/api_jsonrpc.php ZABBIX_TOKEN=...
   python scripts/export_zabbix.py --from 2026-09-01 --to 2026-12-01 --out data/
   ```
   With another monitoring tool, export the same columns in CSV.
2. Fill in `circuits.csv` from the contracts and the invoices. Only the circuit ID is needed to start; the last mile and
   the way into the building are the two columns worth asking the provider for.
3. Add `sites.csv` with their tiers, the provider reports, the claims, the QoS counters and the contacts you have, and
   `settings.json` with your limits. Then build the outputs:
   ```bash
   python -m circuitreview review data/
   ```

The exporter is tested against a local copy of the API's answers, not against every Zabbix: compare a few outages with
the console before relying on it. [docs/circuit-review-runbook.md](docs/circuit-review-runbook.md) has the monthly cycle
and what to do with each finding.

The files describe your sites, their weak points and your prices. Keep them inside your organisation:

- real files at the top level (`circuits*.csv`, `sites*.csv`, `outages*.csv`, `usage*.csv`, `qos*.csv`, `provider-report*.csv`, `claims*.csv`, `contacts*.csv`, `settings.json`, `data/`) and the `output/` folder are excluded from Git by `.gitignore`;
- only the fictional files in `sample_data/` are committed;
- the exporter only calls `.get` methods, and the token is read from the environment and never written to disk.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

GitHub Actions runs them on Python 3.10 and 3.12 on every push, checks that the committed sample data is what the simulator writes, and keeps the demo report and a screenshot as build artifacts.

15 tests: parsing; time spans; two separate circuits with no findings; the ways a backup is not real; a site cut off only when every circuit is down at once; the SLA by month without planned work; credits to claim and too late; repairs, repeats, tickets and reports; capacity and QoS; contracts and contacts; due dates that skip holidays; other column names; the Zabbix exporter against a local server; the demo end to end; and a deterministic demo.

## Next steps

- Ask every provider for the last mile and the route of each circuit, and write it down once.
- Put the failover tests in the change calendar, twice a year for each site.
- Send the claims the first week of every month, with the outages of the month before.
- Run it every month, and keep the score as `previous_score`.

## Background

Built from my work with networks and connectivity providers:

- managing connectivity, hardware and service vendors at a multi-site financial services company, with Cisco switches and routers, comms rooms and DR/BCP tests;
- LAN, WAN and Wi-Fi across Spain, Italy and Turkey in a manufacturing group;
- IP/MPLS networks and QoS, and vendor contract negotiation;
- following up SLAs and OLAs, and availability and capacity management with metrics, trends and plans;
- monitoring with Zabbix and SolarWinds.

Written from scratch with fictional data; no employer data, systems or exports are used.

## Customisation and contact

Want this adapted to your environment? For example:

- your own tiers, limits and the way your contracts count availability;
- the outages and traffic from SolarWinds, PRTG or your SD-WAN console;
- the invoices next to the circuits, to find what is paid and not used;
- the pack as a page in your wiki every month.

Get in touch:

- Website (contact form): [inigogonzalezgarcia.github.io](https://inigogonzalezgarcia.github.io/about.html#contacto)
- LinkedIn: [linkedin.com/in/igonzalez93](https://www.linkedin.com/in/igonzalez93)

## License

MIT
