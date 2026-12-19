"""Step Functions PickBest task handler.

Selects the winning seed per flavor across all Map worker outputs using
(hard_violations, total_cost, seed) and outputs a compact reference payload
aligned with backend/statemachine/seating_workflow.asl.json.
"""

from __future__ import annotations

import time
from typing import Any

from lambdas.common import BadRequestError, log_json, normalize_timings
from solver.models import FLAVORS, CompactPlanResult


def handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """Pick the best CompactPlanResult per flavor across all seeds."""
    t0 = time.perf_counter()
    # Aligned with ASL PickBest input: {event_id, mode, seeds, meta, seed_results}.
    # Also supports legacy/direct {validate_out, seed_results} shape.
    meta = event.get("meta")
    validate_out = event.get("validate_out") or event.get("validated")
    if not isinstance(meta, dict):
        if isinstance(validate_out, dict):
            meta = validate_out.get("meta") if isinstance(validate_out.get("meta"), dict) else validate_out
        else:
            raise BadRequestError("Missing 'meta' (or 'validate_out') in PickBest input")

    seed_results = event.get("seed_results")
    if not isinstance(seed_results, list) or not seed_results:
        raise BadRequestError("Field 'seed_results' must be a non-empty list")

    event_id = str(event.get("event_id") or meta.get("event_id") or "").strip()
    if not event_id:
        raise BadRequestError("Missing 'event_id' in PickBest input")
    mode = str(event.get("mode") or meta.get("mode") or "solve").lower()
    request_id = getattr(context, "aws_request_id", None) or meta.get("request_id")
    started_at = meta.get("started_at")

    best_by_flavor: dict[str, CompactPlanResult] = {}
    for flavor in FLAVORS:
        best_candidate: CompactPlanResult | None = None
        best_key: tuple[int, float, int] | None = None
        for sr in seed_results:
            results_map = sr.get("results") or {}
            raw = results_map.get(flavor)
            if not raw:
                continue
            cand = CompactPlanResult.from_dict(raw)
            key = (cand.hard_violations, float(cand.cost.total_cost), cand.seed)
            if best_key is None or key < best_key:
                best_key = key
                best_candidate = cand
        if best_candidate is None:
            raise BadRequestError(f"No worker result found for flavor '{flavor}'")
        best_by_flavor[flavor] = best_candidate

    flavor_rank = {f: idx for idx, f in enumerate(FLAVORS)}
    if mode == "repair":
        # Prefer feasibility first, then fewest existing-guest moves.
        best_flavor = min(
            FLAVORS,
            key=lambda f: (
                best_by_flavor[f].hard_violations,
                best_by_flavor[f].moved_count,
                float(best_by_flavor[f].cost.total_cost),
                flavor_rank[f],
            ),
        )
    else:
        best_flavor = min(
            FLAVORS,
            key=lambda f: (
                best_by_flavor[f].hard_violations,
                float(best_by_flavor[f].cost.total_cost),
                flavor_rank[f],
            ),
        )

    best_plan = best_by_flavor[best_flavor]
    hard_violations = int(best_plan.hard_violations)
    feasible = hard_violations == 0

    if isinstance(started_at, (int, float)) and not isinstance(started_at, bool):
        elapsed_sec = round(max(0.0, time.time() - float(started_at)), 3)
    else:
        elapsed_sec = round(max(p.elapsed_sec for p in best_by_flavor.values()), 3)

    solve_ms_per_seed: dict[str, float] = {}
    for idx, sr in enumerate(seed_results):
        results_map = sr.get("results") or {}
        seed_val = sr.get("seed")
        if seed_val is None:
            first_raw = next(iter(results_map.values()), None)
            seed_val = first_raw.get("seed", idx) if isinstance(first_raw, dict) else idx
        raw_ms = sr.get("solve_ms")
        if not isinstance(raw_ms, bool) and isinstance(raw_ms, (int, float)) and raw_ms >= 0:
            solve_ms_per_seed[str(seed_val)] = round(float(raw_ms), 2)
        else:
            max_sec = max(
                (float(r.get("elapsed_sec", 0.0)) for r in results_map.values() if isinstance(r, dict)),
                default=0.0,
            )
            solve_ms_per_seed[str(seed_val)] = round(max(0.0, max_sec * 1000.0), 2)

    pick_best_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    timings = normalize_timings(
        validate_ms=meta.get("validate_ms"),
        solve_ms_per_seed=solve_ms_per_seed,
        pick_best_ms=pick_best_ms,
        save_ms=0.0,
        explain_ms=0.0,
        total_ms=round(elapsed_sec * 1000.0, 2),
    )

    meta_out: dict[str, Any] = {
        "event_id": event_id,
        "mode": mode,
        "request_id": request_id,
        "started_at": started_at,
        "validate_ms": timings["validate_ms"],
        "execution_arn": meta.get("execution_arn"),
        "base_version": meta.get("base_version"),
        "base_flavor": meta.get("base_flavor"),
        "move_penalty": meta.get("move_penalty"),
        "frozen_ids": list(meta.get("frozen_ids") or []),
        "new_guests": list(meta.get("new_guests") or []),
        "new_guest_ids": list(meta.get("new_guest_ids") or []),
        "current_assignment": meta.get("current_assignment"),
    }

    out: dict[str, Any] = {
        "event_id": event_id,
        "mode": mode,
        "feasible": feasible,
        "hard_violations": hard_violations,
        "best_flavor": best_flavor,
        "winning_seeds": {f: best_by_flavor[f].seed for f in FLAVORS},
        "compact_winners": {f: best_by_flavor[f].to_dict() for f in FLAVORS},
        "meta": meta_out,
        "timings": timings,
        "elapsed_sec": elapsed_sec,
    }

    log_json(
        "INFO",
        "Selected best plan across seeds",
        request_id=request_id,
        event_id=event_id,
        fn="pick_best",
        extra={
            "mode": mode,
            "feasible": feasible,
            "best_flavor": best_flavor,
            "hard_violations": hard_violations,
            "winning_seeds": out["winning_seeds"],
            "seeds_count": len(seed_results),
            "pick_best_ms": pick_best_ms,
            "elapsed_sec": elapsed_sec,
        },
    )
    return out
