# Export from Zabbix

`scripts/export_zabbix.py` reads the outages and the busy-hour traffic with the Zabbix API. It only calls `event.get`,
`item.get` and `trend.get`.

## Before you start

1. **An API token** for a user with read access to the routers' host group and nothing else.
2. **A tag on the trigger** that says the circuit is down: `circuit` with the circuit ID as its value. A ping to the
   provider's next hop, or to an address beyond it, is a better trigger than the state of the interface: a line can be up
   and carry nothing.
3. **Two tags on each traffic item** (bits per second, in and out): the same `circuit`, and `direction` with `in` or `out`.

The token is sent in the `Authorization: Bearer` header.

## Run it

```bash
export ZABBIX_URL=https://zabbix.example.com/api_jsonrpc.php ZABBIX_TOKEN=...
python scripts/export_zabbix.py --from 2026-09-01 --to 2026-12-01 --out data/
```

`--to` is the day after the last one. `--tag` changes the name of the tag. The times are in the time zone of the computer
that runs it: use the one of the contract.

## What you get

| File | From | To fill in by hand |
|---|---|---|
| `outages.csv` | The problem events of the tagged triggers, with the time they recovered | `ProviderTicket`, `Cause`, `Planned` |
| `usage.csv` | The 95th percentile of the hourly averages in the trends | |

The trends keep one value an hour, so short peaks do not show. If a line feels full and the figure says it is not, look at
the history of that week.
