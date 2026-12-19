"""Step Functions SavePlan task handler.

Loads full event context from DynamoDB, materializes full PlanResult items
(with deterministic reasons and RippleDiff), writes versioned plan items to
DynamoDB (plus new late-RSVP guests in repair mode), and returns a compact
summary so Step Functions Express output stays well under 256 KB.
"""

from __future__ import annotations

import time
from typing import Any

from lambdas.common import (
    BadRequestError,
    ConflictError,
    EVENT_META_SK,
    build_aws_meta,
    get_dynamodb_table,
    guest_sk,
    is_conditional_check_failed,
    load_event_bundle,
    log_json,
    merge_and_sort_guests,
    normalize_timings,
    parse_venue_tables_config,
    plan_flavor_sk,
    plan_meta_sk,
    to_ddb,
    utc_now_iso,
)
from solver.explain import materialize_plan
from solver.models import FLAVORS, CompactPlanResult, PlanResult
from solver.warmth import compute_table_warmth


def handler(
    event: dict[str, Any],
    context: Any = None,
    *,
    table: Any = None,
) -> dict[str, Any]:
    """Materialize winning plans, persist to DynamoDB, and return compact summary."""
    t0 = time.perf_counter()
    meta_in = event.get("meta") if isinstance(event.get("meta"), dict) else {}
    event_id = str(event.get("event_id") or meta_in.get("event_id") or "").strip()
    if not event_id:
        raise BadRequestError("Field 'event_id' is required")

    mode = str(event.get("mode") or meta_in.get("mode") or "solve").lower()
    request_id = getattr(context, "aws_request_id", None) or event.get("request_id") or meta_in.get("request_id")
    compact_winners = event.get("compact_winners")
    if not isinstance(compact_winners, dict) or not compact_winners:
        raise BadRequestError("Field 'compact_winners' must be a non-empty dict")

    best_flavor = str(event.get("best_flavor", "comfort"))
    if best_flavor not in FLAVORS:
        raise BadRequestError(f"Invalid best_flavor: {best_flavor!r}")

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

    guests, new_guest_objs = merge_and_sort_guests(
        bundle["guests"],
        new_guests_raw if mode == "repair" else None,
        frozen_ids=frozen_ids if mode == "repair" else None,
    )

    materialized: dict[str, PlanResult] = {}
    flavors_summary: dict[str, dict[str, Any]] = {}
    for flavor in FLAVORS:
        raw_c = compact_winners.get(flavor)
        if not raw_c:
            continue
        compact = CompactPlanResult.from_dict(raw_c)
        plan = materialize_plan(
            compact=compact,
            guests=guests,
            tables=warmed_tables,
            venue=venue,
            config=config,
            current_assignment=current_assignment,
            frozen_ids=frozen_ids if mode == "repair" else None,
            new_guest_ids=new_guest_ids if mode == "repair" else None,
        )
        materialized[flavor] = plan
        flavors_summary[flavor] = {
            "flavor": plan.flavor,
            "flavor_label": plan.flavor_label,
            "seed": plan.seed,
            "hard_violations": plan.hard_violations,
            "cost": plan.cost.to_dict(),
            "elapsed_sec": round(plan.elapsed_sec, 4),
            "iterations": plan.iterations,
            "moved_count": plan.diff.moved_count if plan.diff is not None else 0,
        }

    if best_flavor not in materialized:
        raise BadRequestError(f"Best flavor '{best_flavor}' missing from materialized plans")

    best_plan = materialized[best_flavor]
    hard_violations = int(best_plan.hard_violations)
    feasible = hard_violations == 0
    diff_dict = (
        best_plan.diff.to_dict()
        if (mode == "repair" and best_plan.diff is not None)
        else None
    )

    raw_latest = meta.get("latest_version")
    next_version = (int(raw_latest) if raw_latest is not None else 0) + 1
    now_iso = utc_now_iso()
    execution_arn = event.get("execution_arn") or meta_in.get("execution_arn")

    started_at = meta_in.get("started_at") if "started_at" in meta_in else event.get("started_at")
    if isinstance(started_at, (int, float)) and not isinstance(started_at, bool):
        elapsed_sec = round(max(0.0, time.time() - float(started_at)), 3)
    else:
        elapsed_sec = round(float(event.get("elapsed_sec", best_plan.elapsed_sec)), 3)

    save_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    timings_in = event.get("timings") if isinstance(event.get("timings"), dict) else {}
    timings = normalize_timings(
        timings_in,
        validate_ms=timings_in.get("validate_ms", meta_in.get("validate_ms")),
        save_ms=save_ms,
        explain_ms=0.0,
        total_ms=round(elapsed_sec * 1000.0, 2),
    )
    aws_meta = build_aws_meta(execution_arn=execution_arn)

    # Atomically claim plan#<v>#meta via conditional write, retrying up to 3x on collision.
    claimed_version: int | None = None
    max_attempts = 4  # initial attempt + 3 retries
    for attempt in range(max_attempts):
        plan_meta_item: dict[str, Any] = {
            "PK": event_id,
            "SK": plan_meta_sk(next_version),
            "version": next_version,
            "mode": mode,
            "feasible": feasible,
            "hard_violations": hard_violations,
            "best_flavor": best_flavor,
            "flavors_summary": flavors_summary,
            "diff": diff_dict,
            "conflict": None,
            "elapsed_sec": elapsed_sec,
            "execution_arn": execution_arn,
            "timings": timings,
            "aws_meta": aws_meta,
            "created_at": now_iso,
            "base_version": meta_in.get("base_version") if "base_version" in meta_in else event.get("base_version"),
            "base_flavor": meta_in.get("base_flavor") if "base_flavor" in meta_in else event.get("base_flavor"),
        }
        try:
            ddb.put_item(
                Item=to_ddb(plan_meta_item),
                ConditionExpression="attribute_not_exists(PK) AND attribute_not_exists(SK)",
            )
            claimed_version = next_version
            break
        except Exception as exc:
            if not is_conditional_check_failed(exc):
                raise
            log_json(
                "WARNING",
                "Plan version collision; retrying bump",
                request_id=request_id,
                event_id=event_id,
                fn="save_plan",
                extra={"collided_version": next_version, "attempt": attempt + 1},
            )
            refreshed = ddb.get_item(Key={"PK": event_id, "SK": EVENT_META_SK}).get("Item") or {}
            refreshed_latest = refreshed.get("latest_version")
            refreshed_int = int(refreshed_latest) if refreshed_latest is not None else 0
            next_version = max(next_version + 1, refreshed_int + 1)

    if claimed_version is None:
        raise ConflictError(
            "Concurrent plan save conflict after retries; please try again"
        )
    next_version = claimed_version

    # Write each full PlanResult item (~76-87 KB << 400 KB DynamoDB item limit).
    for flavor, plan in materialized.items():
        plan_item = plan.to_dict()
        plan_item["PK"] = event_id
        plan_item["SK"] = plan_flavor_sk(next_version, flavor)
        ddb.put_item(Item=to_ddb(plan_item))

    # In repair mode, persist new late-RSVP guests so subsequent GET/repairs see them.
    if mode == "repair" and new_guest_objs:
        with ddb.batch_writer() as writer:
            for g in new_guest_objs:
                g_item = g.to_dict()
                g_item["PK"] = event_id
                g_item["SK"] = guest_sk(g.id)
                writer.put_item(Item=to_ddb(g_item))

    # Update event#meta with latest_version (never move backward) and clear conflict_latest.
    cur_meta_item = ddb.get_item(Key={"PK": event_id, "SK": EVENT_META_SK}).get("Item")
    if cur_meta_item:
        latest_existing = cur_meta_item.get("latest_version")
        latest_int = int(latest_existing) if latest_existing is not None else 0
        updated_meta = dict(meta)
        updated_meta["PK"] = event_id
        updated_meta["SK"] = EVENT_META_SK
        updated_meta["latest_version"] = max(next_version, latest_int)
        updated_meta["updated_at"] = now_iso
        updated_meta["conflict_latest"] = None
        ddb.put_item(Item=to_ddb(updated_meta))

    log_json(
        "INFO",
        "Saved seating plan version",
        request_id=request_id,
        event_id=event_id,
        fn="save_plan",
        extra={
            "mode": mode,
            "version": next_version,
            "best_flavor": best_flavor,
            "feasible": feasible,
            "hard_violations": hard_violations,
            "new_guests_persisted": len(new_guest_objs) if mode == "repair" else 0,
            "save_ms": save_ms,
            "elapsed_sec": elapsed_sec,
        },
    )
    return {
        "event_id": event_id,
        "version": next_version,
        "mode": mode,
        "feasible": feasible,
        "hard_violations": hard_violations,
        "best_flavor": best_flavor,
        "elapsed_sec": elapsed_sec,
        "timings": timings,
        "aws_meta": aws_meta,
        "request_id": request_id,
    }
