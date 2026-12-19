"""Step Functions SolveWorker Map task handler.

Runs deterministic Simulated Annealing across all 3 flavors for a single seed
and returns CompactPlanResult dicts (no verbose reason strings).
"""

from __future__ import annotations

import time
from typing import Any

from lambdas.common import (
    BadRequestError,
    cap_budget_sec,
    log_json,
    unpack_guest,
    unpack_table,
)
from solver.anneal import solve_all_flavors
from solver.config import SolverConfig
from solver.models import Venue


def handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """Execute solve_all_flavors for one Map seed item."""
    t0 = time.perf_counter()
    request_id = getattr(context, "aws_request_id", None) or event.get("request_id")
    event_id = event.get("event_id")
    mode = str(event.get("mode", "solve")).lower()
    if mode not in ("solve", "repair"):
        raise BadRequestError(f"Unsupported mode: {mode!r}")

    seed = event.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise BadRequestError("Field 'seed' must be an integer")

    config = SolverConfig.from_dict(event.get("config") or {})
    budget_sec = cap_budget_sec(event.get("solve_budget_sec"), config)

    venue = Venue.from_dict(event["venue"])
    tables = [unpack_table(t) for t in event.get("tables", [])]
    guests = [unpack_guest(g) for g in event.get("guests", [])]
    if not tables:
        raise BadRequestError("At least one table is required")

    current_assignment = event.get("current_assignment")
    frozen_ids = event.get("frozen_ids") or None
    move_penalty = event.get("move_penalty")
    repair_mode = (mode == "repair") or bool(frozen_ids and current_assignment)

    compact_map = solve_all_flavors(
        guests=guests,
        tables=tables,
        venue=venue,
        config=config,
        seed=seed,
        budget_sec=budget_sec,
        current_assignment=current_assignment,
        frozen_ids=frozen_ids,
        move_penalty=float(move_penalty) if move_penalty is not None else None,
        repair_mode=repair_mode,
    )

    dt = time.perf_counter() - t0
    elapsed = round(dt, 4)
    solve_ms = round(dt * 1000.0, 2)
    results = {flavor: res.to_dict() for flavor, res in compact_map.items()}
    log_json(
        "INFO",
        "Solved single seed",
        request_id=request_id,
        event_id=event_id,
        fn="solve_worker",
        extra={
            "mode": mode,
            "seed": seed,
            "elapsed_sec": elapsed,
            "solve_ms": solve_ms,
            "hv": {f: r["hard_violations"] for f, r in results.items()},
        },
    )
    return {
        "seed": seed,
        "solve_ms": solve_ms,
        "results": results,
    }
