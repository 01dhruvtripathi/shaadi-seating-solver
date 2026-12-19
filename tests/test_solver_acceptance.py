"""Acceptance tests for baseline data, 5-seed solver, determinism, budgets, flavors, and explainability."""

from __future__ import annotations

import json
import time
from collections import defaultdict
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


def _independent_hard_violations(
    guests: list[Guest],
    tables: list[Table],
    table_indices: list[int],
    cfg: SolverConfig,
) -> list[str]:
    errors: list[str] = []
    if len(table_indices) != len(guests):
        return [f"Assignment length {len(table_indices)} != {len(guests)}"]

    by_table: dict[int, list[Guest]] = defaultdict(list)
    guest_table: dict[str, int] = {}
    for g, tidx in zip(guests, table_indices):
        if not (0 <= tidx < len(tables)):
            errors.append(f"Guest {g.id} assigned invalid table index {tidx}")
            continue
        by_table[tidx].append(g)
        guest_table[g.id] = tidx

    for tidx, members in by_table.items():
        t = tables[tidx]
        wc = sum(1 for g in members if g.wheelchair)
        seat_load = len(members) + wc * cfg.wheelchair_extra_seats
        if seat_load > t.capacity:
            errors.append(f"Capacity exceeded at {t.id}: {seat_load}/{t.capacity}")
        if wc > cfg.max_wheelchairs_per_table:
            errors.append(f"Wheelchair limit exceeded at {t.id}: {wc}")
        if wc > 0 and not t.accessible:
            errors.append(f"Wheelchair at inaccessible table {t.id}")
        if any(g.is_elder for g in members) and t.zone == "draughty":
            errors.append(f"Elder at draughty table {t.id}")
        if any(g.is_minor for g in members) and not any(g.can_be_guardian for g in members):
            errors.append(f"Unaccompanied minor at {t.id}")

    seen_pairs: set[tuple[str, str]] = set()
    for g in guests:
        for fid in g.feud_ids:
            pair = (g.id, fid) if g.id < fid else (fid, g.id)
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            if fid in guest_table and g.id in guest_table and guest_table[g.id] == guest_table[fid]:
                errors.append(f"Feud pair {pair} seated together at {tables[guest_table[g.id]].id}")

    return errors


def test_baseline_dataset_counts_and_invariants() -> None:
    guests, tables, venue, cfg, late_rsvp = _load_baseline()
    assert len(guests) == 400
    assert sum(1 for g in guests if g.is_elder) == 14
    assert sum(1 for g in guests if g.wheelchair) == 6

    minors = [g for g in guests if g.is_minor]
    assert 20 <= len(minors) <= 35, f"Expected ~25 minors, got {len(minors)}"

    families: dict[str, list[Guest]] = defaultdict(list)
    guest_by_id = {g.id: g for g in guests}
    assert len(guest_by_id) == 400, "Guest IDs must be unique"
    for g in guests:
        families[g.family_id].append(g)

    for fam_id, members in families.items():
        if any(g.is_minor for g in members):
            assert any(g.can_be_guardian for g in members), (
                f"Family {fam_id} has minor(s) without an adult guardian"
            )

    feud_pairs: set[tuple[str, str]] = set()
    for g in guests:
        for fid in g.feud_ids:
            assert fid in guest_by_id, f"Unknown feud_id {fid} on {g.id}"
            other = guest_by_id[fid]
            assert g.id in other.feud_ids, f"Asymmetric feud between {g.id} and {fid}"
            assert g.family_id != other.family_id, f"Feud pair {g.id}/{fid} in same family {g.family_id}"
            feud_pairs.add((g.id, fid) if g.id < fid else (fid, g.id))
    assert len(feud_pairs) >= 5, f"Expected >= 5 feud pairs, got {len(feud_pairs)}"

    main_tables = [t for t in tables if "reserve" not in t.label.lower()]
    assert len(main_tables) >= 40, f"Expected >= 40 main tables, got {len(main_tables)}"
    total_capacity = sum(t.capacity for t in tables)
    assert total_capacity >= 400 + 6 * cfg.wheelchair_extra_seats + len(late_rsvp)
    assert venue.width_m > 0 and venue.height_m > 0
    assert venue.aisle_x_min < venue.aisle_x_max

    assert len(late_rsvp) == 5
    assert all(g.is_late_rsvp for g in late_rsvp)
    assert len({g.family_id for g in late_rsvp}) == 1
    assert any(g.can_be_guardian for g in late_rsvp)
    assert any(g.is_elder for g in late_rsvp)


def test_solver_five_seeds_feasibility_budgets_determinism_and_flavors() -> None:
    guests, tables, venue, cfg, _ = _load_baseline()
    assert cfg.solve_budget_sec <= 9.0
    assert cfg.per_flavor_budget_sec <= 3.0
    assert tuple(cfg.seeds) == (101, 202, 303, 404, 505)

    first_run: dict[int, dict] = {}
    timings: list[tuple[int, float, dict[str, float]]] = []

    for seed in cfg.seeds:
        t0 = time.perf_counter()
        results = solve_all_flavors(guests, tables, venue, config=cfg, seed=seed)
        wall_sec = time.perf_counter() - t0
        first_run[seed] = results

        assert set(results.keys()) == set(FLAVORS)
        per_flavor_times = {fl: results[fl].elapsed_sec for fl in FLAVORS}
        reported_total = sum(per_flavor_times.values())
        timings.append((seed, wall_sec, per_flavor_times))

        assert wall_sec <= cfg.solve_budget_sec, (
            f"Seed {seed} wall clock {wall_sec:.3f}s exceeded {cfg.solve_budget_sec}s"
        )
        assert reported_total <= cfg.solve_budget_sec, (
            f"Seed {seed} sum(elapsed_sec) {reported_total:.3f}s exceeded {cfg.solve_budget_sec}s"
        )

        for fl in FLAVORS:
            res = results[fl]
            assert res.flavor == fl
            assert res.seed == seed
            assert res.elapsed_sec <= cfg.per_flavor_budget_sec, (
                f"Seed {seed} flavor {fl} took {res.elapsed_sec:.3f}s > {cfg.per_flavor_budget_sec}s"
            )
            assert res.hard_violations == 0, f"Seed {seed} flavor {fl} had {res.hard_violations} hard violations"
            assert res.violations_count == 0
            assert res.cost.hard_cost == 0.0
            indep = _independent_hard_violations(guests, tables, res.table_indices, cfg)
            assert indep == [], f"Independent check failed for seed={seed} flavor={fl}: {indep[:5]}"

        distinct_assignments = {tuple(results[fl].table_indices) for fl in FLAVORS}
        assert len(distinct_assignments) >= 2, (
            f"Seed {seed}: expected at least 2 distinct assignments across flavors"
        )

    # Determinism check across ALL 5 seeds (including 101 and 202)
    for seed in cfg.seeds:
        second = solve_all_flavors(guests, tables, venue, config=cfg, seed=seed)
        for fl in FLAVORS:
            r1 = first_run[seed][fl]
            r2 = second[fl]
            assert r1.table_indices == r2.table_indices, (
                f"Non-deterministic table_indices for seed={seed} flavor={fl}"
            )
            assert r1.cost.to_dict() == r2.cost.to_dict(), (
                f"Non-deterministic cost for seed={seed} flavor={fl}: {r1.cost} != {r2.cost}"
            )

    # Materialize every flavor for seed 101 and assert all 400 guests have non-empty reasons
    for fl in FLAVORS:
        compact = first_run[101][fl]
        plan = materialize_plan(compact, guests, tables, venue, config=cfg)
        validate_plan_dict(plan.to_dict())
        assert len(plan.assignment) == 400
        assert len(plan.reasons) == 400
        for g in guests:
            assert g.id in plan.reasons, f"Missing reasons for {g.id} in flavor={fl}"
            rlist = plan.reasons[g.id]
            assert isinstance(rlist, list) and len(rlist) >= 1, (
                f"Empty reasons list for {g.id} in flavor={fl}"
            )
            assert all(isinstance(s, str) and s.strip() for s in rlist), (
                f"Blank reason entry for {g.id} in flavor={fl}: {rlist!r}"
            )

    # Emit compact timing summary for pytest -s logs
    print("\n[test_solver_acceptance] Timings & Costs:")
    for seed, wall_sec, pf in timings:
        costs = {fl: round(first_run[seed][fl].cost.soft_cost, 1) for fl in FLAVORS}
        print(f"  seed={seed} wall={wall_sec:.3f}s per_flavor={ {k: round(v, 3) for k, v in pf.items()} } soft_costs={costs}")
