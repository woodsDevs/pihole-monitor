<div align="center">

# Pi-hole Monitor

**A lightweight Python service that watches a Pi-hole DNS server for suspicious activity and pushes real-time alerts to your phone.**

![Python](https://img.shields.io/badge/python-3.9%2B-blue?logo=python&logoColor=white)
![Pi-hole](https://img.shields.io/badge/Pi--hole-v6-96060C?logo=pihole&logoColor=white)
![Raspberry Pi](https://img.shields.io/badge/Raspberry%20Pi-supported-C51A4A?logo=raspberrypi&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)

</div>

---

<!-- Replace with a real screenshot of an alert (blur IPs and your topic name) -->
<p align="center">
  <img src="docs/alert-screenshot.png" alt="Example push alert on a phone" width="320">
</p>

## Overview

Pi-hole blocks ads and known-bad domains for every device on a home network, but it won't tell you when something *unusual* is happening. This project polls the Pi-hole v6 API on a schedule, runs a small set of detection heuristics against recent DNS queries, and sends a push notification through [ntfy](https://ntfy.sh) when something looks off, or when Pi-hole itself stops working.

It runs comfortably on a Raspberry Pi alongside Pi-hole: one HTTP check every five minutes, minimal CPU and memory.

## Features

| Detection | What it catches |
|---|---|
| **High-entropy domains** | Random-looking names (e.g. `xk9q2vj8zpl3mw.com`) typical of malware-generated (DGA) domains |
| **Per-device query spikes** | A single device making an unusually large number of DNS queries in one window |
| **Block-rate spikes** | A sudden jump in the share of queries Pi-hole blocks |
| **Health checks** | Pi-hole API unreachable, blocking disabled, or DNS resolution failing |

Also included:

- **Alert cooldowns** so the same issue doesn't spam your phone
- **Configurable thresholds** at the top of the script
- **Secrets kept out of code** via environment variables
- **Runs as a `systemd` service** with automatic restart and journald logging
- **Unit tests** for the detection logic

## How it works

```
 ┌──────────────┐   every 5 min   ┌───────────────┐
 │  monitor.py  │ ──────────────▶ │  Pi-hole API  │
 │ (on the Pi)  │ ◀────────────── │     (v6)      │
 └──────┬───────┘  recent queries └───────────────┘
        │
        │ run checks: entropy, spikes, block rate, health
        ▼
 ┌──────────────┐    HTTPS POST   ┌───────────────┐
 │    ntfy      │ ──────────────▶ │  Your phone   │
 └──────────────┘                 └───────────────┘
```

1. Authenticate to the Pi-hole API with an app password.
2. Pull the last interval's worth of DNS queries.
3. Run each detection check and compare against configured thresholds.
4. Send a push notification for any new finding, with a cooldown per alert type.

## Requirements

- Raspberry Pi (or any Linux host) running **Pi-hole v6**
- **Python 3.9+**
- The [ntfy](https://ntfy.sh) app on your phone ([iOS](https://apps.apple.com/app/ntfy/id1625396347) / [Android](https://play.google.com/store/apps/details?id=io.heckel.ntfy))
- A Pi-hole **app password** (Settings → Web interface/API)

## Quick start

### 1. Clone and install

```bash
git clone https://github.com/woodsDevs/pihole-monitor.git
cd pihole-monitor
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

```ini
PIHOLE_URL=http://localhost/api        # use http://<pi-ip>/api if running on another machine
PIHOLE_PASSWORD=your-app-password
NTFY_TOPIC=your-private-random-topic   # treat this like a password
```

> **Tip:** Pick a long, random ntfy topic name. Anyone who knows it can read or send to it on the public server.

### 3. Run it

```bash
python monitor.py
```

You should see a heartbeat line after each check cycle. Stop with `Ctrl+C`.

### 4. Run it permanently with systemd

Copy `systemd/pihole-monitor.service`, replace `youruser` with your username and adjust paths, then:

```bash
sudo cp systemd/pihole-monitor.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now pihole-monitor
systemctl status pihole-monitor
journalctl -u pihole-monitor -f
```

## Configuration

Thresholds live at the top of `monitor.py`:

| Setting | Default | Description |
|---|---|---|
| `INTERVAL` | `300` | Seconds between checks |
| `CLIENT_SPIKE` | `1000` | Queries from one device per window that triggers an alert |
| `BLOCK_RATE_LIMIT` | `0.45` | Fraction of blocked queries considered unusual |
| `ENTROPY_LIMIT` | `3.8` | Shannon entropy above which a long domain label is flagged |
| `COOLDOWN` | `3600` | Seconds before the same alert can fire again |

Tune these against a week or two of your own network's normal traffic.

## Testing

```bash
pip install -r requirements-dev.txt
pytest
```

To test the full pipeline on a live setup:

- **Outage alert:** disable blocking in the Pi-hole UI and wait one cycle.
- **Suspicious domain:** run `nslookup xk9q2vj8zpl3mw.com` from a device on your network.
- **Query spike:** temporarily lower `CLIENT_SPIKE`, browse for a minute, then restore it.

## Project structure

```
pihole-monitor/
├── monitor.py                      # main service
├── requirements.txt
├── requirements-dev.txt
├── .env.example                    # config template (never commit .env)
├── systemd/
│   └── pihole-monitor.service
├── tests/
│   └── test_detection.py
└── docs/
    └── alert-screenshot.png
```

## Security notes

- Credentials are read from environment variables and `.env` is git-ignored.
- Use a dedicated Pi-hole **app password**, not your admin password, so it can be revoked independently.
- If a secret is ever committed, rotate it immediately. Deleting the file does not remove it from Git history.

## Limitations

This is a heuristic monitor, not an intrusion detection system. Alerts are *indicators worth looking at*, not confirmed threats.

- **Fixed thresholds**, not learned per-device baselines, so you'll need to tune them for your network.
- **Entropy checks produce false positives.** Some CDNs and legitimate services use random-looking subdomains.
- **Can't report its own host going down.** If the Pi loses power, the script dies with it. For outage detection, pair it with an external heartbeat service such as [healthchecks.io](https://healthchecks.io).
- **DNS-level visibility only.** It can't see traffic that bypasses Pi-hole (hardcoded DNS servers, DNS-over-HTTPS in apps, direct-IP connections).

## Roadmap

- [ ] Per-device baselines for query volume
- [ ] Domain allowlist file to suppress known false positives
- [ ] Threat-feed lookups (e.g. URLhaus)
- [ ] External heartbeat ping for host-down detection
- [ ] Daily summary notification
- [ ] YAML configuration file

## License

Released under the [MIT License](LICENSE).

## Author

**Mason Woods** · [GitHub](https://github.com/woodsDevs) · [LinkedIn](https://www.linkedin.com/in/mason-woods-44514b23a)
