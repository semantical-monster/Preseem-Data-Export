# preseem-ip-bytes

> Query a customer's WAN IP usage from the Preseem API — pulls 7-day byte totals for any subscriber IP in your Preseem deployment.

---

## Background

[Preseem](https://preseem.com) is a QoE and traffic-shaping platform used by WISPs and ISPs to manage per-subscriber bandwidth, enforce fair-use policies, and monitor network health. It logs per-IP usage data that's queryable via REST API.

This script retrieves the total data consumption for a given customer WAN IP over the last 7 days — useful for:

- Usage auditing against plan limits
- Billing verification
- Identifying high-consumption subscribers
- Per-customer capacity planning

---

## The API Discovery Problem

Preseem's REST API endpoint structure isn't uniform across tenant configurations. Depending on how your deployment is set up, the usage endpoint might expect the company identifier as a query parameter, a request header, or a path prefix — and the IP itself might be a query param or a path segment.

Rather than picking one pattern and failing silently, this script builds a list of **every reasonable URL variant** and walks through them until it gets a valid JSON response:

```
GET /usage/v1/ips?ip=...&company=...
GET /usage/v1/ip?ip=...&company=...
GET /usage/v1/ips  (X-Preseem-Company header)
GET /companies/{id}/usage/v1/ips?ip=...
GET /usage/v1/companies/{id}/ip/{ip}/bytes
... (11 candidates total per base URL)
```

This makes the script portable across different Preseem deployments without needing to know which endpoint pattern your specific tenant uses.

---

## Requirements

- Python 3.x
- [requests](https://docs.python-requests.org/)

```bash
pip install -r requirements.txt
```

---

## Setup

Set the three variables at the top of the script:

```python
API_KEY    = "your-preseem-api-key"       # from Preseem dashboard → API
COMPANY_ID = "your-preseem-company-id"    # visible in your dashboard URL
WAN_IP     = "the-wan-ip-to-query"        # customer WAN IP
```

Then run:

```bash
python preseem_ip_bytes.py
```

---

## Output

The script prints each URL attempt and its response code, stopping at the first valid JSON response:

```
TRY  https://api.preseem.com/usage/v1/ips?ip=...&company=...
     200  application/json

──────────────────────────────────────────────────────────
  IP:      203.0.113.42
  Period:  last 7 days
  Usage:   142.371 GiB  (152,884,129,792 bytes)
──────────────────────────────────────────────────────────
```

If no endpoint returns valid JSON, the script prints troubleshooting guidance including how to query by `ACCOUNT_ID` instead of IP.

---

## Notes

- The `LOOKBACK_DAYS` constant (default `7`) can be adjusted for longer or shorter windows
- The `sum_bytes()` function handles Preseem's inconsistent response schemas — it recursively searches for byte counts under several known field names (`bytesTotal`, `bytes`, `totalBytes`, `value`) and handles both flat and nested response structures
- Auth uses HTTP Basic with the API key as the username and an empty password, per Preseem's API spec

---

## Stack

`Python` · `REST API` · `Preseem` · `WISP / ISP` · `Network Operations`
