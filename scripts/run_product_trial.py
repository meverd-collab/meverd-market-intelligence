"""Manual one-query, read-only paginated product trial for Torob, Digikala, and Basalam."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

from meverd_market_intelligence import SQLiteObservationStore, build_opportunity_review_report
from meverd_market_intelligence.collectors import NestApiClient, TorobClient

MAX_QUERY_LENGTH = 120
MAX_PAGES_PER_SOURCE = 1000
MAX_TOROB_SELLER_PRODUCTS = 1000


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


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def _summary_markdown(query: str, statuses: dict, counts: dict, report: dict) -> str:
    lines = [
        "# MEVERD product trial", "",
        f"- Query: **{query}**",
        f"- Observed at: {report['generated_at']}",
        f"- Total canonical observations: **{report['input_summary']['observation_count']}**",
        "", "## Source status", "",
        "| Source | Status | Pages | Raw results | Unique observations | Stop reason |",
        "|---|---|---:|---:|---:|---|",
    ]
    for source in ("torob", "digikala", "basalam"):
        item = statuses[source]
        meta = item.get("pagination", {})
        lines.append(
            f"| {source} | {item['status']} | {meta.get('pages_fetched', 0)} "
            f"| {meta.get('raw_results', 0)} | {meta.get('unique_observations', counts.get(source, 0))} "
            f"| {meta.get('termination_reason', 'not_available')} |"
        )
        if item.get("seller_status"):
            lines.append(f"\nTorob seller probe: {item['seller_status']}")
        if item.get("error"):
            lines.append(f"\n{source} error: {item['error']}")
    lines.extend([
        "", "## Collection policy", "",
        "- Pagination continues until an empty/short page, a repeated page, or the emergency 1,000-page safety guard.",
        "- No fixed five-result or fifty-seller truncation is applied.",
        "- Incomplete source records are retained; missing fields remain empty and are flagged.",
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


def _meta(client, source: str | None = None) -> dict[str, Any]:
    if source is not None:
        by_source = getattr(client, "last_search_meta_by_source", {}) or {}
        if source in by_source:
            return dict(by_source[source])
    return dict(getattr(client, "last_search_meta", {}) or {})


def run_trial(
    query: str, *, output_dir: str | Path, database_path: str | Path | None = None,
    torob_client=None, nestapi_client=None, as_of: datetime | None = None,
) -> dict[str, Any]:
    """Collect all source pages available for one query and persist observations."""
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
        source: {"status": "not_started", "request_attempted": False, "pagination": {}}
        for source in ("torob", "digikala", "basalam")
    }

    try:
        statuses["torob"]["request_attempted"] = True
        torob_rows = torob.search(query, max_pages=MAX_PAGES_PER_SOURCE)
        observations.extend(torob_rows)
        statuses["torob"]["status"] = "ok" if torob_rows else "no_results"
        statuses["torob"]["pagination"] = _meta(torob)
        products_by_id = {}
        for item in torob_rows:
            if item.source_record_id:
                products_by_id.setdefault(item.source_record_id, item)
        seller_attempts = seller_successes = seller_failures = seller_offer_count = 0
        seller_stop_reason = None
        selected_products = list(products_by_id.items())[:MAX_TOROB_SELLER_PRODUCTS]
        for product_id, selected in selected_products:
            seller_attempts += 1
            statuses["torob"]["seller_request_attempted"] = True
            try:
                offers = torob.sellers(
                    product_id,
                    product_title=(selected.product or {}).get("title"),
                    product_url=selected.source_url,
                )
                observations.extend(offers)
                seller_successes += 1
                seller_offer_count += len(offers)
            except Exception as exc:
                seller_failures += 1
                statuses["torob"].setdefault("seller_errors", []).append(
                    f"{product_id}:{type(exc).__name__}:{exc}"
                )
                # HTTP 490/429 is a provider/rate gate. Stop probing immediately instead of
                # generating hundreds of identical failures and unnecessary external requests.
                if getattr(exc, "status_code", None) in {429, 490}:
                    seller_stop_reason = f"provider_http_{exc.status_code}"
                    break
        statuses["torob"]["seller_products_available"] = len(products_by_id)
        statuses["torob"]["seller_products_skipped_after_stop"] = (
            max(0, len(selected_products) - seller_attempts) if seller_stop_reason else 0
        )
        if seller_stop_reason:
            statuses["torob"]["seller_stop_reason"] = seller_stop_reason
        statuses["torob"]["seller_products_attempted"] = seller_attempts
        statuses["torob"]["seller_products_guard"] = MAX_TOROB_SELLER_PRODUCTS
        statuses["torob"]["seller_offer_count"] = seller_offer_count
        if not products_by_id:
            statuses["torob"]["seller_status"] = "skipped:no_product_key"
        elif seller_stop_reason:
            statuses["torob"]["seller_status"] = (
                f"stopped:{seller_stop_reason}:{seller_successes}_products_ok:"
                f"{seller_failures}_failed:{statuses['torob']['seller_products_skipped_after_stop']}_skipped"
            )
        elif seller_failures:
            statuses["torob"]["seller_status"] = f"partial:{seller_successes}_products_ok:{seller_failures}_failed"
        else:
            statuses["torob"]["seller_status"] = f"ok:{seller_successes}_products:{seller_offer_count}_offers"
    except Exception as exc:
        statuses["torob"]["status"] = "failed"
        statuses["torob"]["error"] = f"{type(exc).__name__}:{exc}"

    for source in ("digikala", "basalam"):
        try:
            statuses[source]["request_attempted"] = True
            rows = nestapi.search(source, query, max_pages=MAX_PAGES_PER_SOURCE)
            observations.extend(rows)
            statuses[source]["status"] = "ok" if rows else "no_results"
            statuses[source]["pagination"] = _meta(nestapi, source)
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
        "trial_schema_version": "product-live-trial-v2",
        "query": query,
        "generated_at": timestamp.isoformat(),
        "collection_policy": {
            "read_only": True,
            "fixed_result_cap_per_source": None,
            "pagination": "continue_until_source_end_or_repeated_page",
            "max_pages_per_source_emergency_guard": MAX_PAGES_PER_SOURCE,
            "torob_seller_offer_cap": None,
            "torob_seller_product_probe_emergency_guard": MAX_TOROB_SELLER_PRODUCTS,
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
    seller_status = statuses["torob"].get("seller_status", "")
    seller_failures = int(seller_status.startswith(("partial:", "stopped:")))
    seller_guarded = statuses["torob"].get("seller_products_available", 0) > MAX_TOROB_SELLER_PRODUCTS
    guarded = sum(1 for item in statuses.values()
                  if item.get("pagination", {}).get("termination_reason") == "max_pages_safety_guard")
    guarded += int(seller_guarded)
    if seller_guarded:
        statuses["torob"]["seller_status"] = "partial_seller_product_guard_reached"
    successful = sum(1 for item in statuses.values() if item["status"] in {"ok", "no_results"})
    payload["exit_status"] = "all_sources_failed" if successful == 0 else ("partial" if failed or guarded or seller_failures else "completed")
    for item in statuses.values():
        if item.get("pagination", {}).get("termination_reason") == "max_pages_safety_guard":
            item["status"] = "partial_max_pages_guard_reached"
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one paginated, read-only product trial.")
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
