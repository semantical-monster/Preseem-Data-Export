"""
preseem_ip_bytes.py
───────────────────
Query a customer's 7-day WAN IP usage from the Preseem API.

Use Case:
    Preseem is a QoE and traffic-shaping platform used by WISPs and ISPs.
    It logs per-subscriber usage data that can be retrieved via REST API.
    This script pulls the total byte count for a given WAN IP over the
    last 7 days — useful for usage auditing, billing verification, and
    capacity planning on a per-customer basis.

API Discovery:
    Preseem's endpoint structure varies across tenant configurations.
    Rather than guessing one URL and failing silently, this script builds
    a list of every reasonable URL pattern (query-param, header injection,
    path-prefix, path-parameter) and walks through them until one returns
    valid JSON. This makes it portable across different Preseem deployments
    without requiring documentation for each tenant's specific setup.

Usage:
    1. Set API_KEY, COMPANY_ID, and WAN_IP below
    2. Run:  python preseem_ip_bytes.py

Dependencies:
    requests

Author: semantical-monster
"""

import json
import requests
from datetime import datetime, timedelta, timezone

# ── Configuration ──────────────────────────────────────────────────────────────

API_KEY    = "your-preseem-api-key"
COMPANY_ID = "your-preseem-company-id"   # visible in your Preseem dashboard URL
WAN_IP     = "the-wan-ip-to-query"       # customer WAN IP to look up

BASES = [
    "https://api.preseem.com",
    # Uncomment if your tenant uses a company-scoped host:
    # f"https://{COMPANY_ID}.api.preseem.com",
]

LOOKBACK_DAYS = 7

# ── Time window ────────────────────────────────────────────────────────────────

end   = datetime.now(timezone.utc)
start = end - timedelta(days=LOOKBACK_DAYS)
COMMON = {
    "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
    "end":   end.strftime("%Y-%m-%dT%H:%M:%SZ"),
}

# ── Byte extraction ────────────────────────────────────────────────────────────

def sum_bytes(payload) -> int:
    """
    Recursively extract a total byte count from an unknown JSON structure.
    Preseem responses may nest the usage value under different field names
    depending on endpoint and firmware version — this handles all known variants.
    """
    if isinstance(payload, dict):
        for key in ("bytesTotal", "bytes", "totalBytes", "value"):
            if key in payload and isinstance(payload[key], (int, float)):
                return int(payload[key])
        if "data" in payload:
            return sum_bytes(payload["data"])
        return 0
    if isinstance(payload, list):
        return sum(sum_bytes(item) for item in payload)
    return 0

# ── API endpoint candidates ────────────────────────────────────────────────────
# Build every reasonable URL pattern for the Preseem usage API.
# Different tenant configurations expose usage data at different paths.
# This approach tries all of them and stops at the first valid JSON response.

candidates = []
for base in BASES:
    # Company as query parameter
    candidates.append((f"{base}/usage/v1/ips", {"ip": WAN_IP, **COMMON, "company": COMPANY_ID}, None))
    candidates.append((f"{base}/usage/v1/ip",  {"ip": WAN_IP, **COMMON, "company": COMPANY_ID}, None))
    # Company as request header
    candidates.append((f"{base}/usage/v1/ips", {"ip": WAN_IP, **COMMON}, {"X-Preseem-Company": COMPANY_ID}))
    candidates.append((f"{base}/usage/v1/ip",  {"ip": WAN_IP, **COMMON}, {"X-Preseem-Company": COMPANY_ID}))
    # Company as path prefix
    candidates.append((f"{base}/companies/{COMPANY_ID}/usage/v1/ips", {"ip": WAN_IP, **COMMON}, None))
    candidates.append((f"{base}/companies/{COMPANY_ID}/usage/v1/ip",  {"ip": WAN_IP, **COMMON}, None))
    candidates.append((f"{base}/usage/v1/companies/{COMPANY_ID}/ips", {"ip": WAN_IP, **COMMON}, None))
    candidates.append((f"{base}/usage/v1/companies/{COMPANY_ID}/ip",  {"ip": WAN_IP, **COMMON}, None))
    # IP as path parameter
    candidates.append((f"{base}/usage/v1/ip/{WAN_IP}/bytes",                         {**COMMON, "company": COMPANY_ID}, None))
    candidates.append((f"{base}/companies/{COMPANY_ID}/usage/v1/ip/{WAN_IP}/bytes",   COMMON, None))
    candidates.append((f"{base}/usage/v1/companies/{COMPANY_ID}/ip/{WAN_IP}/bytes",   COMMON, None))

# ── Query ──────────────────────────────────────────────────────────────────────

session = requests.Session()
session.auth = (API_KEY, "")
session.headers.update({"Accept": "application/json"})

success = False
for url, params, extra_headers in candidates:
    try:
        headers = dict(session.headers)
        if extra_headers:
            headers.update(extra_headers)

        r     = session.get(url, params=params, headers=headers, timeout=25)
        ctype = r.headers.get("Content-Type", "")

        print(f"\nTRY  {r.url}")
        print(f"     {r.status_code}  {ctype}")

        if not r.ok or "json" not in ctype.lower():
            print(f"     {(r.text or '')[:240]}")
            continue

        data  = r.json()
        total = sum_bytes(data)
        gib   = total / (1024 ** 3)

        print(json.dumps(data, indent=2)[:600])
        print(f"\n{'─'*60}")
        print(f"  IP:      {WAN_IP}")
        print(f"  Period:  last {LOOKBACK_DAYS} days")
        print(f"  Usage:   {gib:.3f} GiB  ({total:,} bytes)")
        print(f"{'─'*60}")

        success = True
        break

    except Exception as exc:
        print(f"ERR  {url}: {exc}")

if not success:
    print("\nNo successful response from any endpoint candidate.")
    print("Troubleshooting steps:")
    print("  1. Verify API_KEY and COMPANY_ID are correct.")
    print("  2. Confirm WAN_IP has traffic logged in Preseem for the last 7 days.")
    print("  3. Try querying by ACCOUNT_ID instead:")
    print("     GET {BASE}/metrics/v1/account/{ACCOUNT_ID}/bytes?start&end")
    print("  4. Check if your tenant uses a company-scoped base URL:")
    print(f"     https://{COMPANY_ID}.api.preseem.com")
