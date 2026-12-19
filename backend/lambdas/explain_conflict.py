"""Step Functions ExplainConflict task handler.

Loads full event context from DynamoDB, runs deterministic arithmetic conflict
analysis with ranked fixes (no LLM), persists event#meta.conflict_latest, and
returns a compact response payload.
"""

from __future__ import annotations

import time
from typing import Any

from lambdas.common import (
    BadRequestError,
    EVENT_META_SK,
    build_aws_meta,
    get_dynamodb_table,
    load_event_bundle,
    log_json,
    merge_and_sort_guests,
    normalize_timings,
    parse_venue_tables_config,
    to_ddb,
    utc_now_iso,
)
from solver.conflict import explain_conflicts
from solver.explain import materialize_plan
from solver.models import FLAVORS, CompactPlanResult, Violation
from solver.warmth import compute_table_warmth


def handler(
    event: dict[str, Any],
    context: Any = None,
    *,
    table: Any = None,
) -> dict[str, Any]:
    """Explain infeasibility deterministically and store latest conflict report."""
    t0 = time.perf_counter()
    meta_in = event.get("meta") if isinstance(event.get("meta"), dict) else {}
    event_id = str(event.get("event_id") or meta_in.get("event_id") or "").strip()
    if not event_id:
        raise BadRequestError("Field 'event_id' is required")

    mode = str(event.get("mode") or meta_in.get("mode") or "solve").lower()
    request_id = getattr(context, "aws_request_id", None) or event.get("request_id") or meta_in.get("request_id")
    best_flavor = str(event.get("best_flavor", "comfort"))
    if best_flavor not in FLAVORS:
        best_flavor = "comfort"

    ddb = table if table is not None else get_dynamodb_table()
    bundle = load_event_bundle(ddb, event_id)
    meta = bundle["meta"]
    venue, tables, config = parse_venue_tables_config(bundle)
    warmed_tables = compute_table_warmth(tables, venue, config)

    new_guests_raw = list(meta_in.get("new_guests") if "new_guests" in meta_in else (event.get("new_guests") or []))
    frozen_ids = list(meta_in.get("frozen_ids") if "frozen_ids" in meta_in else (event.get("frozen_ids") or []))
    new_guest_ids = list(meta_in.get("new_guest_ids") if "new_guest_ids" in meta_in else (event.get("new_guest_ids") or []))
    raw_ca = meta_in.get("current_assignment") if "current_assignment" in meta_in else event.get("current_assignment")
    current_assignment = raw_ca if mode == "repair" else None

    guests, _ = merge_and_sort_guests(
        bundle["guests"],
        new_guests_raw if mode == "repair" else None,
        frozen_ids=frozen_ids if mode == "repair" else None,
    )

    violations: list[Violation] = []
    compact_winners = event.get("compact_winners") or {}
    raw_best = compact_winners.get(best_flavor)
    if raw_best:
        compact = CompactPlanResult.from_dict(raw_best)
        best_plan = materialize_plan(
            compact=compact,
            guests=guests,
            tables=warmed_tables,
            venue=venue,
            config=config,
            current_assignment=current_assignment,
            frozen_ids=frozen_ids if mode == "repair" else None,
            new_guest_ids=new_guest_ids if mode == "repair" else None,
        )
        violations = best_plan.violations

    report = explain_conflicts(
        guests=guests,
        tables=warmed_tables,
        venue=venue,
        violations=violations,
        config=config,
        frozen_ids=frozen_ids if mode == "repair" else None,
        current_assignment=current_assignment,
    )
    conflict_dict = report.to_dict()

    started_at = meta_in.get("started_at") if "started_at" in meta_in else event.get("started_at")
    if isinstance(started_at, (int, float)) and not isinstance(started_at, bool):
        elapsed_sec = round(max(0.0, time.time() - float(started_at)), 3)
    else:
        elapsed_sec = round(float(event.get("elapsed_sec", 0.0)), 3)

    explain_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    timings_in = event.get("timings") if isinstance(event.get("timings"), dict) else {}
    timings = normalize_timings(
        timings_in,
        validate_ms=timings_in.get("validate_ms", meta_in.get("validate_ms")),
        save_ms=0.0,
        explain_ms=explain_ms,
        total_ms=round(elapsed_sec * 1000.0, 2),
    )
    execution_arn = event.get("execution_arn") or meta_in.get("execution_arn")
    aws_meta = build_aws_meta(execution_arn=execution_arn)

    # Persist conflict_latest on event#meta so GET /plan/{eventId} surfaces it.
    now_iso = utc_now_iso()
    updated_meta = dict(meta)
    updated_meta["PK"] = event_id
    updated_meta["SK"] = EVENT_META_SK
    updated_meta["conflict_latest"] = conflict_dict
    updated_meta["timings_latest"] = timings
    updated_meta["aws_meta_latest"] = aws_meta
    updated_meta["updated_at"] = now_iso
    ddb.put_item(Item=to_ddb(updated_meta))

    hard_violations = int(event.get("hard_violations", report.hard_violations))
    log_json(
        "INFO",
        "Generated deterministic conflict report",
        request_id=request_id,
        event_id=event_id,
        fn="explain_conflict",
        extra={
            "mode": mode,
            "hard_violations": hard_violations,
            "conflicts": len(report.conflicts),
            "fixes": len(report.fixes),
            "explain_ms": explain_ms,
            "elapsed_sec": elapsed_sec,
        },
    )
    return {
        "event_id": event_id,
        "mode": mode,
        "feasible": False,
        "hard_violations": hard_violations,
        "best_flavor": best_flavor,
        "conflict": conflict_dict,
        "elapsed_sec": elapsed_sec,
        "timings": timings,
        "aws_meta": aws_meta,
        "request_id": request_id,
    }
