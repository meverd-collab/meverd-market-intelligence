"""One-request-per-source, read-only diagnostics for Torob seller details and Basalam."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

from meverd_market_intelligence.collectors.nestapi import NestApiClient
from meverd_market_intelligence.collectors.torob import TorobClient


def run_probes(query: str, torob_product_id: str) -> dict:
    report = {
        "query": query,
        "torob_product_id": torob_product_id,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "request_budget": {"torob_seller_details": 1, "basalam_search_page_1": 1},
        "sources": {},
    }

    request_attempts = {"torob_seller_details": 0, "basalam_search_page_1": 0}
    torob = TorobClient(timeout=20)
    try:
        request_attempts["torob_seller_details"] += 1
        rows = torob.sellers(torob_product_id)
        report["sources"]["torob"] = {
            "status": "ok",
            "seller_offers_returned": len(rows),
            "http_status": 200,
        }
    except Exception as exc:
        report["sources"]["torob"] = {
            "status": "error",
            "error_type": type(exc).__name__,
            "diagnostic": str(exc)[:700],
            "http_status": getattr(exc, "status_code", None),
        }

    nestapi = NestApiClient(timeout=20)
    try:
        request_attempts["basalam_search_page_1"] += 1
        rows = nestapi.search("basalam", query, max_pages=1)
        report["sources"]["basalam"] = {
            "status": "ok",
            "observations_returned": len(rows),
            "http_status": 200,
            "pagination": nestapi.last_search_meta_by_source.get("basalam", {}),
        }
    except Exception as exc:
        report["sources"]["basalam"] = {
            "status": "error",
            "error_type": type(exc).__name__,
            "diagnostic": str(exc)[:700],
            "http_status": getattr(exc, "status_code", None),
            "provider_code": getattr(exc, "provider_code", None),
        }

    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["request_attempts"] = request_attempts
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", required=True)
    parser.add_argument("--torob-product-id", required=True)
    args = parser.parse_args()
    result = run_probes(args.query.strip(), args.torob_product_id.strip())
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    print(rendered)
    with open("live-probe-report.json", "w", encoding="utf-8") as handle:
        handle.write(rendered + "\n")
    # Provider errors are diagnostic outcomes, not script crashes.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
