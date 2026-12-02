"""Post-deploy check: run every dashboard and alert-rule expression against a live Prometheus.

A query that Prometheus rejects (typo, wrong function, bad label matcher) fails the run. A query
that merely returns no data is reported but not an error: many series appear only once something
happens (a failed sync, a Web Vitals sample).

Usage: python scripts/smoke_queries.py [prometheus-url]   (default http://127.0.0.1:9090)
Stdlib only, so the deploy workflow needs no extra installation. The address is 127.0.0.1 on
purpose: on Windows `localhost` first tries IPv6 and waits about two seconds per request, which made
the check take minutes.
"""

import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRAFANA_VARS = {"$__rate_interval": "5m", "$__interval": "1m", "$__range": "24h"}


def expressions() -> list[tuple[str, str]]:
    found = []
    for path in sorted((ROOT / "grafana" / "dashboards").rglob("*.json")):
        data = json.loads(path.read_text("utf-8"))
        for panel in data["panels"]:
            if panel.get("datasource", {}).get("type") != "prometheus":
                continue  # Loki queries are checked by Loki itself
            for target in panel.get("targets", []):
                found.append((f"{path.parent.name}/{panel['title']}", target["expr"]))
    for path in sorted((ROOT / "prometheus" / "rules").glob("*.yml")):
        text = path.read_text("utf-8")
        for match in re.finditer(r"^\s+expr:\s*(.+)$", text, re.M):
            found.append((f"rule/{path.name}", match.group(1).strip()))
    return found


def query(base: str, expr: str) -> dict:
    for variable, value in GRAFANA_VARS.items():
        expr = expr.replace(variable, value)
    url = f"{base}/api/v1/query?" + urllib.parse.urlencode({"query": expr})
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:  # Prometheus answers 400 with a JSON error body
        return json.load(error)


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:9090"
    failed, empty = [], []
    items = expressions()
    for where, expr in items:
        result = query(base, expr)
        if result.get("status") != "success":
            failed.append((where, expr, result.get("error", "unknown error")))
        elif not result["data"]["result"]:
            empty.append(where)
    print(f"{len(items)} expressions checked, {len(empty)} without data yet, {len(failed)} invalid")
    for where in empty:
        print(f"  no data: {where}")
    for where, expr, error in failed:
        print(f"  INVALID: {where}: {expr}\n           {error}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
