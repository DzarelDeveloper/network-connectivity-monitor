# Network Connectivity Monitor

A local Python dashboard for diagnosing intermittent connectivity. Compare gateway reachability, public ICMP replies, DNS resolution and HTTPS responses in one view. Record outages in SQLite and export them as CSV for troubleshooting.

**Python 3.10+ · Standard library only · Local dashboard · Offline demo**

## Quick start

Download the repository ZIP, extract it and open a terminal in the directory containing `main.py`. Start with the offline demo.

| Platform | Demo | Live monitoring |
| --- | --- | --- |
| Windows | `py main.py --demo` | `py main.py` |
| Linux or macOS | `python3 main.py --demo` | `python3 main.py` |

The browser opens a local dashboard. If it does not open, use the exact 127.0.0.1 URL printed in the terminal. Keep the terminal open. Stop with Ctrl+C.

The demo runs entirely in memory. After six seconds the simulated external checks start failing. A second failed round triggers an outage. At about 22 seconds the connection recovers. Select **Export CSV** to inspect the record. Restart without `--demo` for live checks.

## Reading the dashboard

| Status | Interpretation |
| --- | --- |
| CHECKING | Waiting for the first sample |
| CONNECTED | Both HTTPS checks succeeded and available ping checks passed |
| DEGRADED | Results disagree, evidence is incomplete or a failure awaits confirmation |
| INTERNET UNAVAILABLE | Two consecutive external failures without a positive reply. The gateway responds or its state is unknown |
| LOCAL NETWORK UNAVAILABLE | External failure coincides with a failed gateway ping |

A failed ping alone cannot establish an outage. A filtered gateway, VPN, captive portal or blocked test service can affect the result. Status describes reachability from this computer. It does not identify the cause or measure bandwidth.

- **RTT** averages measurable public ping replies from the latest round.
- **Ping loss** uses up to 20 recent public ICMP samples. A recovered connection can still show past losses.
- **N/A** means a measurement is unavailable. Enable your OS ping utility for ICMP data. Gateway detection uses IPv4 routes.
- **Alerts** require browser support, permission and an open dashboard. The dashboard shows transitions even if notifications are blocked.

## Running without a browser

```sh
python3 main.py --quiet --port 8765
python3 main.py --once
python3 -m unittest discover -s tests -v
```

Run each command separately. The first serves the dashboard on a fixed loopback port. The second prints one JSON sample without saving it. A single sample cannot confirm a sustained outage. On Windows substitute `py` for `python3`.

| Local endpoint | Output |
| --- | --- |
| `/` | Dashboard |
| `/state` | Latest JSON snapshot and five recent outages |
| `/history.csv` | Outage records with Unix timestamps in seconds, duration and scope |

## Data and privacy

Live mode waits ten seconds between completed rounds. It pings the default gateway, 1.1.1.1 and 8.8.8.8 and requests `/generate_204` over HTTPS from connectivitycheck.gstatic.com and cp.cloudflare.com. DNS resolution uses the operating system. These services receive ordinary probe traffic. The application sends no history to them.

Live history stays in `~/.network-connectivity-monitor.sqlite`. Use one live instance per user. Outage duration starts at confirmation and ends at the first successful external response. An interrupted session is closed at its last recorded sample on restart. The dashboard is limited to loopback. Do not expose it through a public proxy.

## Development

`connectivity.py` collects observations, `monitor.py` classifies rounds, `storage.py` stores events, and `main.py` serves `index.html`. Tests use simulated network conditions and local HTTP servers. No external network is required for the test suite.
