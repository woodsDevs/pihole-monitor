#!/usr/bin/env python3
import math, os, socket, time
from collections import Counter

import requests
from dotenv import load_dotenv

load_dotenv()
#loads sensitive info from .env file

INTERVAL = 300             # seconds between checks
CLIENT_SPIKE = 1000        # queries per window from one device
BLOCK_RATE_LIMIT = 0.45    # fraction of queries blocked that counts as unusual
ENTROPY_LIMIT = 3.8
COOLDOWN = 3600            # seconds before the same alert can repeat
BLOCKED = ("GRAVITY", "REGEX", "DENYLIST")

last_alert = {}


def entropy(s):
    counts = Counter(s)
    return -sum(c / len(s) * math.log2(c / len(s)) for c in counts.values())


def is_suspicious_domain(domain):
    label = domain.split(".")[0]
    return len(label) >= 12 and entropy(label) > ENTROPY_LIMIT


def alert(ntfy_url, key, title, msg):
    if time.time() - last_alert.get(key, 0) < COOLDOWN:
        return
    last_alert[key] = time.time()
    try:
        requests.post(ntfy_url, data=msg.encode(), headers={"Title": title}, timeout=10)
    except requests.RequestException as e:
        print("ntfy failed:", e, flush=True)


def login(base, password):
    r = requests.post(f"{base}/auth", json={"password": password}, timeout=10)
    if r.status_code != 200:
        raise RuntimeError(f"Login failed: HTTP {r.status_code}, body starts: {r.text[:200]!r}")
    return {"sid": r.json()["session"]["sid"]}


def check_health(base, headers, notify):
    try:
        r = requests.get(f"{base}/dns/blocking", headers=headers, timeout=10)
        if r.json().get("blocking") != "enabled":
            notify("blocking_off", "Pi-hole blocking disabled", "Blocking is not enabled.")
    except requests.RequestException:
        notify("api_down", "Pi-hole API unreachable", "Could not reach the Pi-hole API.")
    try:
        socket.setdefaulttimeout(5)
        socket.gethostbyname("example.com")
    except OSError:
        notify("dns_down", "DNS resolution failing", "Lookup of example.com failed.")


def check_traffic(base, headers, notify):
    now = int(time.time())
    r = requests.get(f"{base}/queries", headers=headers, timeout=30,
                     params={"from": now - INTERVAL, "until": now, "length": 10000})
    queries = r.json().get("queries", [])
    if not queries:
        return

    blocked = sum(1 for q in queries if any(b in q["status"] for b in BLOCKED))
    if len(queries) > 100 and blocked / len(queries) > BLOCK_RATE_LIMIT:
        notify("block_rate", "High block rate",
               f"{blocked}/{len(queries)} queries blocked in the last {INTERVAL // 60} min.")

    for ip, n in Counter(q["client"]["ip"] for q in queries).items():
        if n > CLIENT_SPIKE:
            notify(f"client_{ip}", "Query spike",
                   f"{ip} made {n} queries in {INTERVAL // 60} min.")

    for q in queries:
        if is_suspicious_domain(q["domain"]):
            notify(f"dga_{q['domain']}", "Suspicious domain",
                   f"{q['client']['ip']} looked up {q['domain']}")


def main():
    base = os.getenv("PIHOLE_URL", "http://localhost/api")
    password = os.environ["PIHOLE_PASSWORD"]
    ntfy_url = "https://ntfy.sh/" + os.environ["NTFY_TOPIC"]

    def notify(key, title, msg):
        alert(ntfy_url, key, title, msg)

    while True:
        try:
            headers = login(base, password)
            check_health(base, headers, notify)
            check_traffic(base, headers, notify)
            print("cycle complete", time.strftime("%H:%M:%S"), flush=True)
            requests.delete(f"{base}/auth", headers=headers, timeout=10)
        except Exception as e:
            notify("script_error", "Monitor script error", str(e))
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()