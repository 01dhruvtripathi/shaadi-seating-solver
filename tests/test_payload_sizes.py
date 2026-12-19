"""Payload size guardrail tests for Express Step Functions (256 KB) and DynamoDB (400 KB)."""

from __future__ import annotations

import json
from pathlib import Path

from solver.anneal import solve_all_flavors
from solver.config import DEFAULT_CONFIG, SolverConfig
from solver.explain import materialize_plan
from solver.models import (
    FLAVORS,
    Guest,
    Table,
    Venue,
    validate_guest_dict,
    validate_table_dict,
    validate_venue_dict,
)
from solver.warmth import compute_table_warmth

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
STEP_FUNCTIONS_EXPRESS_LIMIT = 262_144  # 256 KB
DYNAMODB_ITEM_LIMIT = 409_600  # 400 KB


def _json_bytes(obj: dict) -> int:
    return len(json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def _load_baseline() -> tuple[list[Guest], list[Table], Venue, SolverConfig, list[Guest]]:
    data = json.loads((DATA_DIR / "demo_baseline.json").read_text(encoding="utf-8"))
    venue = validate_venue_dict(data["venue"])
    tables = compute_table_warmth(
        [validate_table_dict(t) for t in data["tables"]], venue, DEFAULT_CONFIG
    )
    guests = [validate_guest_dict(g) for g in data["guests"]]
    cfg = SolverConfig.from_dict(data.get("config", {})) if data.get("config") else DEFAULT_CONFIG
    late_rsvp = [validate_guest_dict(g) for g in data.get("late_rsvp_demo", [])]
    return guests, tables, venue, cfg, late_rsvp


def test_express_step_functions_map_output_under_256kb() -> None:
    guests, tables, venue, cfg, _ = _load_baseline()

    seed_outputs = []
    for seed in cfg.seeds:
        results = solve_all_flavors(guests, tables, venue, config=cfg, seed=seed)
        seed_outputs.append(
            {
                "seed": seed,
                "results": {fl: results[fl].to_dict() for fl in FLAVORS},
            }
        )

    compact_guests = [
        {
            "id": g.id,
            "family_id": g.family_id,
            "age": g.age,
            "e": int(g.is_elder),
            "w": int(g.wheelchair),
            "m": int(g.is_minor),
            "s": g.side[0],
            "d": g.diet[0],
            "f": g.feud_ids,
        }
        for g in guests
    ]
    compact_tables = [
        {
            "id": t.id,
            "x": t.x,
            "y": t.y,
            "cap": t.capacity,
            "acc": int(t.accessible),
            "z": t.zone[0],
            "w": round(t.warmth, 3),
        }
        for t in tables
    ]
    map_output = {
        "event_id": "demo-baseline",
        "version": 1,
        "scenario": "baseline",
        "venue": venue.to_dict(),
        "tables": compact_tables,
        "guests_meta": compact_guests,
        "map_results": seed_outputs,
    }
    compact_size = _json_bytes(map_output)
    map_only_size = _json_bytes({"map_results": seed_outputs})
    assert compact_size < STEP_FUNCTIONS_EXPRESS_LIMIT, (
        f"Express Step Functions Map output too large: {compact_size} >= {STEP_FUNCTIONS_EXPRESS_LIMIT}"
    )

    print(
        f"\n[test_payload_sizes] Express SFN map_only={map_only_size:,} B, "
        f"with_compact_meta={compact_size:,} B / {STEP_FUNCTIONS_EXPRESS_LIMIT:,} B limit "
        f"({compact_size * 100.0 / STEP_FUNCTIONS_EXPRESS_LIMIT:.1f}%)"
    )


def test_dynamodb_plan_items_under_400kb() -> None:
    guests, tables, venue, cfg, late_rsvp = _load_baseline()
    results = solve_all_flavors(guests, tables, venue, config=cfg, seed=101)

    sizes: dict[str, int] = {}
    for fl in FLAVORS:
        plan = materialize_plan(results[fl], guests, tables, venue, config=cfg)
        ddb_item = {
            "PK": "EVENT#demo-baseline",
            "SK": f"plan#1#{fl}",
            **plan.to_dict(),
        }
        item_bytes = _json_bytes(ddb_item)
        sizes[fl] = item_bytes
        assert item_bytes < DYNAMODB_ITEM_LIMIT, (
            f"DynamoDB item plan#1#{fl} too large: {item_bytes} >= {DYNAMODB_ITEM_LIMIT}"
        )

    # Also test a repair-mode plan item including diff for 405 guests
    base_assign = {g.id: tables[idx].id for g, idx in zip(guests, results["comfort"].table_indices)}
    frozen_ids = [g.id for g in guests[:40]]
    combined = guests + late_rsvp
    repair_results = solve_all_flavors(
        combined,
        tables,
        venue,
        config=cfg,
        seed=101,
        current_assignment=base_assign,
        frozen_ids=frozen_ids,
        repair_mode=True,
    )
    repair_plan = materialize_plan(
        repair_results["fewest_changes"],
        combined,
        tables,
        venue,
        config=cfg,
        current_assignment=base_assign,
        frozen_ids=frozen_ids,
        new_guest_ids=[g.id for g in late_rsvp],
    )
    repair_item = {
        "PK": "EVENT#demo-baseline",
        "SK": "plan#2#fewest_changes",
        **repair_plan.to_dict(),
    }
    repair_bytes = _json_bytes(repair_item)
    assert repair_bytes < DYNAMODB_ITEM_LIMIT, (
        f"DynamoDB repair item plan#2#fewest_changes too large: {repair_bytes} >= {DYNAMODB_ITEM_LIMIT}"
    )

    print(
        f"[test_payload_sizes] DDB plan#1 sizes: { {k: f'{v:,} B' for k, v in sizes.items()} }, "
        f"repair plan#2#fewest_changes={repair_bytes:,} B / {DYNAMODB_ITEM_LIMIT:,} B limit"
    )
