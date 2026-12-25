# Data format

Put the files in one folder and run `python -m circuitreview review <folder>`. Only `circuits.csv` is required. Column
names are forgiving (the alternatives in `circuitreview/model.py` are accepted, any order, comma or semicolon, UTF-8 or
UTF-16). Dates: `2026-12-24`, `2026-12-24 09:00` or `24/12/2026 09:00`. Months: `2026-11` or `11/2026`.

## circuits.csv (required)

| Column | Example | Notes |
|---|---|---|
| `Circuit` | `GET-01` | The ID on the contract, the same in every file |
| `Site` | `Getafe warehouse` | As in `sites.csv`. A site that is not there counts as tier 3 |
| `Service`, `Provider` | `Internet`, `Carrier A` | |
| `LastMile` | `Carrier A` | Who owns the line that reaches the building. It is often not the provider |
| `Entry` | `Gate 1 duct` | The way into the building |
| `Role` | `Primary`, `Backup` | `Secondary` and `Standby` count as backup; anything else is primary |
| `Mbps` | `500` | |
| `SLA`, `RepairHours` | `99.9`, `4` | Availability a month and time to repair. Empty: not checked |
| `MonthlyCost`, `CreditPct` | `980`, `20` | The credit is a share of the monthly fee for each month below the SLA |
| `ContractEnd`, `NoticeDays`, `AutoRenew` | `2027-10-31`, `90`, `Yes` | The last day to give notice is the end minus the notice |
| `Owner` | `Network team` | |
| `LastFailoverTest` | `2026-05-20` | On the backup circuit |

## The other files

| File | Columns | Notes |
|---|---|---|
| `sites.csv` | `Site`, `Tier`, `Status`, `People`, `Owner` | Tier 1 is critical. `Closed` sites are only checked for circuits still paid |
| `outages.csv` | `Circuit`, `Start`, `End`, `ProviderTicket`, `Cause`, `Planned` | An empty `End` means it is still down. `Planned` work counts for CUT-OFF and not for the SLA |
| `usage.csv` | `Circuit`, `P95In`, `P95Out` | Mbps in the busy hour (95th percentile). The higher one is used |
| `qos.csv` | `Circuit`, `Class`, `ReservedMbps`, `PeakMbps`, `DropPct` | One row for each class. `Best effort`, `Default` and `Scavenger` may drop |
| `provider-report.csv` | `Circuit`, `Month`, `Availability` | What the provider says |
| `claims.csv` | `Circuit`, `Month`, `Status` | Any row means it was claimed |
| `contacts.csv` | `Provider`, `Level`, `LastConfirmed` | The oldest date of each provider counts |

## settings.json

| Setting | Default | Meaning |
|---|---|---|
| `organisation`, `currency`, `review` | | Name, currency and the date and time of the review |
| `months` | 3 | Full calendar months looked at, before the month of the review |
| `test_days` | 180 | A failover is tested this often |
| `usage_amber`, `usage_red` | 80, 95 | Busy hour as a share of the line |
| `drop_pct` | 1.0 | Drops allowed in a class that is not best effort |
| `repeated` | 3 | Outages of one circuit in the period |
| `report_gap` | 0.05 | Points between your measure and the provider's |
| `claim_days` | 60 | Days after the end of the month to claim. Look it up in the contract |
| `notice_days` | 60 | How close the last day to give notice has to be |
| `contact_days` | 120 | How often the escalation list is confirmed |
| `holidays` | | Due dates skip them, and the weekends |
| `score_amber`, `score_red`, `previous_score` | 90, 60 | |
| `owners` | | Who each kind of finding goes to |

## How it is calculated

- **Availability:** the minutes of the calendar month without unplanned outages, over all the minutes of the month. Overlapping outages of a circuit count once, and one that crosses midnight on the last day is shared between the two months.
- **Cut off:** the time when every circuit of the site was down at once, planned work included.
- **Credit:** `MonthlyCost` × `CreditPct` for each month below the SLA. It is an estimate: many contracts use bands.
- **Real backup:** `no` with CUT-OFF, ONE-CIRCUIT or SAME-PATH; `unknown` with PATH-UNKNOWN; `yes` with two circuits and none of them.
- **Score:** the share of circuits with no finding. The result is red with any red finding or a score below `score_red`, amber with any other finding or a score below `score_amber`, and green otherwise.
