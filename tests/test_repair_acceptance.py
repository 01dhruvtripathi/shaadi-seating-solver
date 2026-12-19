"""Acceptance tests for repair mode with frozen guests and late RSVP family of 5."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from solver.anneal import solve_all_flavors, solve_single
from solver.config import DEFAULT_CONFIG, SolverConfig
from solver.explain import materialize_plan
from solver.models import (
    FLAVORS,
    Guest,
    Table,
    Venue,
    validate_guest_dict,
    validate_plan_dict,
    validate_table_dict,
    validate_venue_dict,
)
from solver.warmth import compute_table_warmth

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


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


def _select_40_frozen_guests(guests: list[Guest]) -> list[str]:
    by_family: dict[str, list[Guest]] = defaultdict(list)
    for g in guests:
        by_family[g.family_id].append(g)

    chosen: list[str] = []
    chosen_set: set[str] = set()

    # Include at least 1 complete family containing a minor (and its guardian).
    minor_fam = next(
        (members for members in by_family.values() if any(g.is_minor for g in members)),
        None,
    )
    assert minor_fam is not None
    for g in minor_fam:
        chosen.append(g.id)
        chosen_set.add(g.id)

    # Include at least 1 elder (and their family if not already chosen).
    elder_guest = next((g for g in guests if g.is_elder and g.id not in chosen_set), None)
    assert elder_guest is not None
    for g in by_family[elder_guest.family_id]:
        if g.id not in chosen_set and len(chosen) < 40:
            chosen.append(g.id)
            chosen_set.add(g.id)

    # Fill up to exactly 40 frozen guests deterministically.
    for g in guests:
        if len(chosen) >= 40:
            break
        if g.id not in chosen_set:
            chosen.append(g.id)
            chosen_set.add(g.id)

    assert len(chosen) == 40
    guest_map = {g.id: g for g in guests}
    assert any(guest_map[gid].is_minor for gid in chosen)
    assert any(guest_map[gid].is_elder for gid in chosen)
    return chosen


def test_repair_mode_late_rsvp_family_with_40_frozen() -> None:
    base_guests, tables, venue, cfg, late_rsvp = _load_baseline()
    assert len(late_rsvp) == 5

    # Solve feasible baseline plan first.
    base_compact = solve_single(
        base_guests, tables, venue, config=cfg, seed=101, flavor="comfort"
    )
    assert base_compact.hard_violations == 0
    base_assignment = {g.id: tables[idx].id for g, idx in zip(base_guests, base_compact.table_indices)}

    frozen_ids = _select_40_frozen_guests(base_guests)
    frozen_set = set(frozen_ids)
    new_guest_ids = [g.id for g in late_rsvp]

    combined_guests = base_guests + late_rsvp
    repair_results = solve_all_flavors(
        combined_guests,
        tables,
        venue,
        config=cfg,
        seed=101,
        current_assignment=base_assignment,
        frozen_ids=frozen_ids,
        repair_mode=True,
    )
    assert set(repair_results.keys()) == set(FLAVORS)

    # Every flavor must respect hard constraints and frozen guests.
    for fl in FLAVORS:
        res = repair_results[fl]
        assert res.hard_violations == 0, f"Repair flavor {fl} had {res.hard_violations} hard violations"
        assert res.elapsed_sec <= cfg.per_flavor_budget_sec, (
            f"Repair flavor {fl} exceeded budget: {res.elapsed_sec:.3f}s"
        )
        new_assign = {g.id: tables[idx].id for g, idx in zip(combined_guests, res.table_indices)}
        moved_frozen = [gid for gid in frozen_ids if new_assign[gid] != base_assignment[gid]]
        assert moved_frozen == [], f"Repair flavor {fl} moved frozen guests: {moved_frozen}"

    # Verify fewest_changes flavor meets ripple bound <= 12 and diff contract.
    fewest_compact = repair_results["fewest_changes"]
    plan = materialize_plan(
        fewest_compact,
        combined_guests,
        tables,
        venue,
        config=cfg,
        current_assignment=base_assignment,
        frozen_ids=frozen_ids,
        new_guest_ids=new_guest_ids,
    )
    validate_plan_dict(plan.to_dict())

    assert plan.hard_violations == 0
    assert len(plan.assignment) == 405
    assert len(plan.reasons) == 405
    assert all(len(plan.reasons[g.id]) >= 1 for g in combined_guests)

    diff = plan.diff
    assert diff is not None
    assert diff.frozen_count == 40
    assert diff.frozen_moved_count == 0
    assert set(diff.added_guests) == set(new_guest_ids)
    assert len(diff.added_guests) == 5
    assert diff.moved_count <= cfg.repair_max_moves_family_5, (
        f"Expected moved_count <= {cfg.repair_max_moves_family_5}, got {diff.moved_count}"
    )
    assert len(diff.moved_guests) == diff.moved_count

    for move in diff.moved_guests:
        assert move.is_new is False
        assert move.guest_id not in frozen_set
        assert move.from_table == base_assignment[move.guest_id]
        assert move.to_table == plan.assignment[move.guest_id]
        assert move.from_table != move.to_table
        assert isinstance(move.reason, str) and move.reason.strip()

    # Double-check actual diff matches reported diff
    actual_moved = [
        g.id for g in base_guests if plan.assignment[g.id] != base_assignment[g.id]
    ]
    assert len(actual_moved) == diff.moved_count
    assert set(actual_moved) == {m.guest_id for m in diff.moved_guests}

    # Also verify comfort repair diff (non-empty moved_guests with reasons)
    comfort_plan = materialize_plan(
        repair_results["comfort"],
        combined_guests,
        tables,
        venue,
        config=cfg,
        current_assignment=base_assignment,
        frozen_ids=frozen_ids,
        new_guest_ids=new_guest_ids,
    )
    validate_plan_dict(comfort_plan.to_dict())
    assert comfort_plan.diff is not None
    assert comfort_plan.diff.frozen_moved_count == 0
    assert set(comfort_plan.diff.added_guests) == set(new_guest_ids)
    assert len(comfort_plan.diff.moved_guests) == comfort_plan.diff.moved_count
    assert comfort_plan.diff.moved_count > 0, "Expected comfort repair to exercise non-empty moved_guests"
    for move in comfort_plan.diff.moved_guests:
        assert move.is_new is False
        assert move.guest_id not in frozen_set
        assert move.from_table == base_assignment[move.guest_id]
        assert move.to_table == comfort_plan.assignment[move.guest_id]
        assert move.from_table != move.to_table
        assert isinstance(move.reason, str) and move.reason.strip()

    print(
        f"\n[test_repair_acceptance] fewest_changes moved_count={diff.moved_count}, "
        f"added={len(diff.added_guests)}, frozen={diff.frozen_count}, "
        f"elapsed={fewest_compact.elapsed_sec:.3f}s, "
        f"other_moves={{comfort:{repair_results['comfort'].moved_count}, family:{repair_results['family'].moved_count}}}"
    )
