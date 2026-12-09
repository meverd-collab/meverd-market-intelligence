"""One-query bounded read-only product trial for Torob, Digikala, and Basalam."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import hashlib
from pathlib import Path
import sys
from typing import Any

from meverd_market_intelligence import SQLiteObservationStore, build_opportunity_review_report
from meverd_market_intelligence.collectors import NestApiClient, TorobClient

MAX_QUERY_LENGTH = 120
TOROB_PAGE_SIZE = 50
DIGIKALA_PAGE_SIZE = 20
MAX_PAGES_PER_SOURCE = 1000


def validate_query(query: str) -> str:
    if not isinstance(query, str):
        raise TypeError("product_query_must_be_text")
    normalized = query.strip()
    if len(normalized) < 2:
        raise ValueError("product_query_must_contain_at_least_2_characters")
    if len(normalized) > MAX_QUERY_LENGTH:
        raise ValueError(f"product_query_must_not_exceed_{MAX_QUERY_LENGTH}_characters")
    if any(ord(char) < 32 for char in normalized):
        raise ValueError("product_query_contains_control_characters")
    return normalized


def _page_fingerprint(rows: list[MarketObservation]) -> str:
    """Stable fingerprint used to detect providers that ignore page numbers."""
    payload = [item.raw for item in rows]
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _collect_pages(fetch_page, *, page_size: int, stop_on_short_page: bool) -> tuple[list[MarketObservation], dict[str, Any]]:
    """Read sequential pages until exhaustion, repetition, or an emergency safety ceiling."""
    collected: list[MarketObservation] = []
    seen_page_fingerprints: set[str] = set()
    pages_fetched = 0
    stop_reason = "safety_page_ceiling_reached"
    page_error = None
    for page in range(1, MAX_PAGES_PER_SOURCE + 1):
        pages_fetched += 1
        try:
            rows = fetch_page(page)
        except Exception as exc:
            stop_reason = "page_request_failed"
            page_error = f"{type(exc).__name__}:{exc}"
            break
        if not rows:
            stop_reason = "empty_page"
            break
        fingerprint = _page_fingerprint(rows)
        if fingerprint in seen_page_fingerprints:
            stop_reason = "repeated_page_provider_may_ignore_pagination"
            break
        seen_page_fingerprints.add(fingerprint)
        collected.extend(rows)
        if stop_on_short_page and len(rows) < page_size:
            stop_reason = "short_final_page"
            break
    metadata = {"pages_fetched": pages_fetched, "stop_reason": stop_reason,
                "safety_page_ceiling": MAX_PAGES_PER_SOURCE}
    if page_error:
        metadata["error"] = page_error
    return collected, metadata


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def _summary_markdown(query: str, statuses: dict, counts: dict, report: dict) -> str:
    lines = [
        "# MEVERD product trial", "",
        f"- Query: **{query}**",
        f"- Observed at: {report['generated_at']}",
        f"- Total canonical observations: **{report['input_summary']['observation_count']}**",
        "", "## Source status", "",
        "| Source | Status | Records persisted | Pages fetched | Stop reason |", "|---|---|---:|---:|---|",
    ]
    for source in ("torob", "digikala", "basalam"):
        item = statuses[source]
        pagination = item.get("pagination", {})
        lines.append(
            f"| {source} | {item['status']} | {counts.get(source, 0)} | "
            f"{pagination.get('pages_fetched', 0)} | {pagination.get('stop_reason', 'not_started')} |"
        )
        if item.get("error"):
            lines.append(f"\n{source} error: {item['error']}")
        if source == "torob" and item.get("seller_requests") is not None:
            lines.append(
                f"\nTorob seller requests: {item['seller_requests']}; "
                f"successful products: {item.get('seller_products_succeeded', 0)}; "
                f"failed products: {len(item.get('seller_products_failed', []))}"
            )
    lines.extend([
        "", "## Evidence limitations", "",
        "- Listings and seller counts are not proof of completed sales or demand.",
        "- Asking prices are not verified transaction prices.",
        "- No cross-source SKU is automatically confirmed or merged.",
        "- Candidates remain unreviewed until a human reviewer records a decision.",
        "- No margin, ROI, or profitability is inferred.",
        "- Collection is read-only; no seller contact, purchase, or other commercial action occurred.",
        "", "## Artifacts", "",
        "- observations.sqlite3: append-only local observation ledger.",
        "- observations.json: canonical source records with raw payloads and provenance.",
        "- report.json: identity suggestions, quote blockers, history, and evidence-readiness report.",
    ])
    return "\n".join(lines) + "\n"


def run_trial(
    query: str, *, output_dir: str | Path, database_path: str | Path | None = None,
    torob_client=None, nestapi_client=None, as_of: datetime | None = None,
) -> dict[str, Any]:
    """Collect one bounded query and persist observations; clients are injectable for tests."""
    query = validate_query(query)
    timestamp = as_of or datetime.now(timezone.utc)
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("as_of_must_be_timezone_aware")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    db_path = Path(database_path) if database_path else out / "observations.sqlite3"
    db_path.parent.mkdir(parents=True, exist_ok=True)

    torob = torob_client or TorobClient(timeout=20.0, max_response_bytes=1_000_000)
    nestapi = nestapi_client or NestApiClient(timeout=20.0, max_response_bytes=1_000_000)
    observations = []
    statuses: dict[str, dict[str, Any]] = {
        source: {"status": "not_started", "request_attempted": False}
        for source in ("torob", "digikala", "basalam")
    }

    try:
        torob_rows, torob_pagination = _collect_pages(
            lambda page: torob.search(query, limit=TOROB_PAGE_SIZE, page=page - 1),
            page_size=TOROB_PAGE_SIZE, stop_on_short_page=True,
        )
        statuses["torob"]["request_attempted"] = torob_pagination["pages_fetched"] > 0
        statuses["torob"]["pagination"] = torob_pagination
        observations.extend(torob_rows)
        if torob_pagination.get("error"):
            statuses["torob"]["status"] = "partial" if torob_rows else "failed"
            statuses["torob"]["error"] = torob_pagination["error"]
        else:
            statuses["torob"]["status"] = "ok" if torob_rows else "no_results"

        # Fetch the complete seller-offer response for every distinct Torob product key.
        product_rows: dict[str, MarketObservation] = {}
        for item in torob_rows:
            if item.source_record_id:
                product_rows.setdefault(item.source_record_id, item)
        seller_successes = 0
        seller_failures = []
        seller_requests = 0
        for product_id, selected in product_rows.items():
            seller_requests += 1
            try:
                offers = torob.sellers(
                    product_id,
                    product_title=(selected.product or {}).get("title"),
                    product_url=selected.source_url,
                )
                observations.extend(offers)
                seller_successes += 1
            except Exception as exc:
                seller_failures.append({
                    "product_id": product_id,
                    "error": f"{type(exc).__name__}:{exc}",
                })
        statuses["torob"]["seller_requests"] = seller_requests
        statuses["torob"]["seller_products_succeeded"] = seller_successes
        statuses["torob"]["seller_products_failed"] = seller_failures
        if seller_failures and statuses["torob"]["status"] == "ok":
            statuses["torob"]["status"] = "partial"
    except Exception as exc:
        statuses["torob"]["status"] = "failed"
        statuses["torob"]["error"] = f"{type(exc).__name__}:{exc}"

    for source in ("digikala", "basalam"):
        try:
            page_size = DIGIKALA_PAGE_SIZE if source == "digikala" else 1
            rows, pagination = _collect_pages(
                lambda page, selected_source=source: nestapi.search(
                    selected_source, query, limit=DIGIKALA_PAGE_SIZE, page=page
                ),
                page_size=page_size,
                stop_on_short_page=(source == "digikala"),
            )
            statuses[source]["request_attempted"] = pagination["pages_fetched"] > 0
            statuses[source]["pagination"] = pagination
            observations.extend(rows)
            if pagination.get("error"):
                statuses[source]["status"] = "partial" if rows else "failed"
                statuses[source]["error"] = pagination["error"]
            else:
                statuses[source]["status"] = "ok" if rows else "no_results"
        except Exception as exc:
            statuses[source]["status"] = "failed"
            statuses[source]["error"] = f"{type(exc).__name__}:{exc}"

    with SQLiteObservationStore(db_path) as store:
        persistence = store.append_observations(observations)
        current_ids = {item.observation_id for item in observations}
        persisted_observations = [
            item for item in store.load_observations()
            if item.observation_id in current_ids
        ]

    report = build_opportunity_review_report(
        persisted_observations, as_of=timestamp, max_age_days=30, max_identity_pairs=500,
    )
    source_counts = report["input_summary"]["source_counts"]
    payload = {
        "trial_schema_version": "product-live-trial-v1",
        "query": query,
        "generated_at": timestamp.isoformat(),
        "collection_policy": {
            "read_only": True,
            "pagination_page_safety_ceiling": MAX_PAGES_PER_SOURCE,
            "torob_search_requests": int(statuses["torob"].get("pagination", {}).get("pages_fetched", 0)),
            "torob_seller_requests": int(statuses["torob"].get("seller_requests", 0)),
            "digikala_search_requests": int(statuses["digikala"].get("pagination", {}).get("pages_fetched", 0)),
            "basalam_search_requests": int(statuses["basalam"].get("pagination", {}).get("pages_fetched", 0)),
            "request_timeout_seconds": 20,
            "max_response_bytes_per_request": 1_000_000,
            "scheduled_execution": False,
            "commercial_actions": False,
        },
        "source_status": statuses,
        "persistence": persistence,
        "source_counts": source_counts,
        "observation_count": len(persisted_observations),
        "observations": [item.to_dict() for item in persisted_observations],
        "opportunity_review_report": report,
    }
    _write_json(out / "observations.json", payload["observations"])
    _write_json(out / "report.json", payload)
    (out / "summary.md").write_text(_summary_markdown(query, statuses, source_counts, report), encoding="utf-8")
    payload["output_files"] = {
        "database": str(db_path), "observations": str(out / "observations.json"),
        "report": str(out / "report.json"), "summary": str(out / "summary.md"),
    }
    failed = sum(1 for item in statuses.values() if item["status"] == "failed")
    successful = sum(1 for item in statuses.values() if item["status"] in {"ok", "no_results", "partial"})
    has_partial = any(item["status"] == "partial" for item in statuses.values())
    payload["exit_status"] = "all_sources_failed" if successful == 0 else ("partial" if failed or has_partial else "completed")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one bounded read-only product trial.")
    parser.add_argument("--query", required=True, help="One product name or search phrase.")
    parser.add_argument("--output-dir", default="trial-output")
    parser.add_argument("--database", default=None, help="Optional persistent SQLite path.")
    args = parser.parse_args(argv)
    try:
        result = run_trial(args.query, output_dir=args.output_dir, database_path=args.database)
    except Exception as exc:
        print(f"PRODUCT_TRIAL_FATAL={type(exc).__name__}:{exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "query": result["query"], "exit_status": result["exit_status"],
        "source_status": result["source_status"], "persistence": result["persistence"],
        "source_counts": result["source_counts"], "output_files": result["output_files"],
    }, ensure_ascii=False, indent=2))
    return 0 if result["exit_status"] in {"completed", "partial"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
