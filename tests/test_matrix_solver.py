"""Comprehensive solver test matrix (Matrix #1-#5 + T4 fix verification).

Covers:
1. Unit + 10,000-move incremental delta fuzz + SolverConfig validation.
2. Property-based Hypothesis tests on planted-feasible random weddings.
3. Golden regression snapshot against tests/golden/baseline_golden.json.
4. Edge cases (elders, wheelchairs, huge family, feud clique, 1 table,
   exact capacity, duplicate guest IDs, empty list, unicode, long names,
   T3 repair edge cases & F_LATE_DEMO ripple check).
5. Scale/perf matrix (100/250/400/500 guests x table sizes 8/10/12),
   payload limits (256 KB SFN / 400 KB DDB), and T4 top-fix auto-apply.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings, strategies as st

from solver.anneal import solve_all_flavors, solve_single
from solver.config import DEFAULT_CONFIG, SolverConfig, WarmthConfig
from solver.conflict import explain_conflicts
from solver.cost import ProblemIndex, SeatingState, evaluate_full
from solver.explain import materialize_plan
from solver.models import (
    FLAVORS,
    ConflictReport,
    CostBreakdown,
    Fixture,
    Guest,
    Table,
    Venue,
    validate_guest_dict,
    validate_plan_dict,
    validate_table_dict,
    validate_venue_dict,
)
from solver.warmth import classify_zone, compute_table_warmth, compute_warmth_grid, warmth_at_point

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
GOLDEN_PATH = Path(__file__).resolve().parent / "golden" / "baseline_golden.json"

STEP_FUNCTIONS_EXPRESS_LIMIT = 262_144  # 256 KB
DYNAMODB_ITEM_LIMIT = 409_600  # 400 KB

BREAKDOWN_FIELDS = (
    "hard_cost",
    "soft_cost",
    "total_cost",
    "family_split",
    "elder_warmth",
    "side_imbalance",
    "diet_split",
    "friend_split",
    "move_penalty",
)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _json_bytes(obj: dict[str, Any]) -> int:
    return len(json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def _sha256_table_indices(table_indices: list[int]) -> str:
    payload = ",".join(str(x) for x in table_indices).encode("ascii")
    return hashlib.sha256(payload).hexdigest()


def _load_scenario(
    filename: str,
) -> tuple[list[Guest], list[Table], Venue, SolverConfig, list[Guest]]:
    data = json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))
    venue = validate_venue_dict(data["venue"])
    cfg = SolverConfig.from_dict(data.get("config", {})) if data.get("config") else DEFAULT_CONFIG
    tables = compute_table_warmth(
        [validate_table_dict(t) for t in data["tables"]], venue, cfg
    )
    guests = [validate_guest_dict(g) for g in data["guests"]]
    late_rsvp = [validate_guest_dict(g) for g in data.get("late_rsvp_demo", [])]
    return guests, tables, venue, cfg, late_rsvp


def _assert_breakdown_close(
    inc: CostBreakdown,
    oracle: CostBreakdown,
    tol: float = 1e-5,
    ctx: str = "",
) -> float:
    max_err = 0.0
    for field_name in BREAKDOWN_FIELDS:
        va = getattr(inc, field_name)
        vb = getattr(oracle, field_name)
        err = abs(va - vb)
        if err > max_err:
            max_err = err
        assert math.isclose(va, vb, rel_tol=0.0, abs_tol=tol), (
            f"CostBreakdown.{field_name} mismatch {ctx}: "
            f"inc={va!r}, oracle={vb!r}, diff={err:.3e}"
        )
    return max_err


def _independent_hard_violations(
    guests: list[Guest],
    tables: list[Table],
    table_indices: list[int],
    cfg: SolverConfig,
    frozen_ids: set[str] | None = None,
    baseline_assignment: dict[str, str] | None = None,
) -> list[str]:
    errors: list[str] = []
    if len(table_indices) != len(guests):
        return [f"Assignment length {len(table_indices)} != guests length {len(guests)}"]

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
        if any(g.is_elder or g.age >= cfg.elder_age_threshold for g in members) and t.zone == "draughty":
            errors.append(f"Elder at draughty table {t.id}")
        minors = [g for g in members if g.is_minor or g.age < cfg.minor_age_threshold]
        guardians = [
            g for g in members if g.can_be_guardian and not (g.is_minor or g.age < cfg.minor_age_threshold)
        ]
        if minors and not guardians:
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

    if frozen_ids and baseline_assignment:
        for g in guests:
            if g.id in frozen_ids and g.id in baseline_assignment and g.id in guest_table:
                if tables[guest_table[g.id]].id != baseline_assignment[g.id]:
                    errors.append(
                        f"Frozen guest {g.id} moved: {baseline_assignment[g.id]} -> {tables[guest_table[g.id]].id}"
                    )

    return errors


def _simple_warm_venue(
    width_m: float = 24.0,
    height_m: float = 18.0,
    extra_fixtures: list[Fixture] | None = None,
) -> Venue:
    fixtures = [
        Fixture(id="H1", type="heater", x=width_m * 0.5, y=height_m * 0.5, weight=25.0, enabled=True),
    ]
    if extra_fixtures:
        fixtures.extend(extra_fixtures)
    return Venue(
        width_m=width_m,
        height_m=height_m,
        aisle_x_min=width_m * 0.45,
        aisle_x_max=width_m * 0.55,
        fixtures=fixtures,
    )


def _apply_conflict_fix(
    fix: Any,
    guests: list[Guest],
    tables: list[Table],
    venue: Venue,
    config: SolverConfig,
) -> tuple[list[Guest], list[Table], Venue, SolverConfig]:
    """Programmatically apply a ConflictFix action_type/params to scenario inputs."""
    new_guests = [Guest.from_dict(g.to_dict()) for g in guests]
    new_tables = [Table.from_dict(t.to_dict()) for t in tables]
    new_fixtures = [Fixture.from_dict(f.to_dict()) for f in venue.fixtures]
    new_config = SolverConfig.from_dict(config.to_dict())
    params = fix.params

    if fix.action_type == "add_heater":
        mode = params.get("mode")
        if mode == "enable_existing":
            target_ids = set(params.get("fixture_ids") or [])
            if "fixture_id" in params:
                target_ids.add(params["fixture_id"])
            enabled_val = bool(params.get("enabled", True))
            updated: list[Fixture] = []
            for f in new_fixtures:
                if f.id in target_ids:
                    updated.append(
                        Fixture(
                            id=f.id,
                            type=f.type,
                            x=f.x,
                            y=f.y,
                            weight=f.weight,
                            enabled=enabled_val,
                            label=f.label,
                        )
                    )
                else:
                    updated.append(f)
            new_fixtures = updated
        elif mode == "add_portable":
            new_fixtures.append(
                Fixture(
                    id=f"H_FIX_{len(new_fixtures) + 1}",
                    type="heater",
                    x=float(params["x"]),
                    y=float(params["y"]),
                    weight=float(params.get("weight", new_config.warmth.heater_weight)),
                    enabled=True,
                    label="Auto-applied portable heater",
                )
            )
        else:
            raise AssertionError(f"Unsupported add_heater mode: {mode!r} in {params}")
    elif fix.action_type == "convert_accessible":
        target_tid = params["table_id"]
        found = False
        for t in new_tables:
            if t.id == target_tid:
                t.accessible = True
                found = True
        assert found, f"convert_accessible target table {target_tid!r} not found"
    elif fix.action_type == "add_table":
        count = int(params.get("count", 1))
        cap = int(params.get("capacity", 10))
        acc = bool(params.get("accessible", False))
        pref = params.get("zone_preference", "neutral")
        heaters = [f for f in new_fixtures if f.type == "heater" and f.enabled]
        if pref == "warm" and heaters:
            base_x, base_y = heaters[0].x, heaters[0].y
        else:
            base_x, base_y = venue.width_m * 0.5, venue.height_m * 0.5
        existing_ids = {t.id for t in new_tables}
        for i in range(count):
            idx = len(new_tables) + 1
            tid = f"T_FIX_{idx:02d}"
            while tid in existing_ids:
                idx += 1
                tid = f"T_FIX_{idx:02d}"
            existing_ids.add(tid)
            new_tables.append(
                Table(
                    id=tid,
                    x=min(venue.width_m - 1.0, max(1.0, base_x + i * 1.0)),
                    y=base_y,
                    capacity=cap,
                    accessible=acc,
                    near_aisle=acc,
                    label=f"{tid} (Auto Reserve)",
                )
            )
    elif fix.action_type == "relax_rule":
        rule = params.get("rule")
        if rule == "elder_draughty":
            target_gids = set(params.get("guest_ids", []))
            for g in new_guests:
                if g.id in target_gids:
                    g.is_elder = False
                    g.age = min(g.age, new_config.elder_age_threshold - 1)
        else:
            raise AssertionError(f"Unsupported relax_rule: {rule!r}")
    else:
        raise AssertionError(f"Unsupported action_type for auto-apply: {fix.action_type!r}")

    new_venue = Venue(
        name=venue.name,
        width_m=venue.width_m,
        height_m=venue.height_m,
        aisle_x_min=venue.aisle_x_min,
        aisle_x_max=venue.aisle_x_max,
        fixtures=new_fixtures,
    )
    new_tables = compute_table_warmth(new_tables, new_venue, new_config)
    return new_guests, new_tables, new_venue, new_config


# ---------------------------------------------------------------------------
# #1 Unit + 10,000-move incremental delta fuzz + SolverConfig validation
# ---------------------------------------------------------------------------


def test_matrix_1_incremental_fuzz_10k_moves_baseline() -> None:
    """10,000 random single/swap/atomic-family moves on 400-guest baseline."""
    guests, tables, venue, cfg, _ = _load_scenario("demo_baseline.json")
    rng_init = random.Random(202601)
    init_assign = [rng_init.randrange(len(tables)) for _ in range(len(guests))]
    baseline_map = {g.id: tables[idx].id for g, idx in zip(guests, init_assign)}

    # Freeze 45 guests spanning multiple families (incl. elders, minors, WC).
    frozen_ids = [guests[i * 8].id for i in range(45)]
    problem = ProblemIndex(
        guests=guests,
        tables=tables,
        venue=venue,
        config=cfg,
        frozen_ids=frozen_ids,
        baseline_assignment=baseline_map,
    )
    weights = cfg.effective_weights("comfort", repair_mode=False)
    state = SeatingState(problem, init_assign, weights)

    oracle_cb, oracle_hv, _ = evaluate_full(problem, state.assignment, weights)
    max_cost_err = _assert_breakdown_close(state.cost_breakdown(), oracle_cb, tol=1e-5, ctx="init")
    assert state.hard_violations_count() == oracle_hv

    rng = random.Random(1337)
    n_g = problem.n_guests
    n_t = problem.n_tables
    n_f = len(problem.family_members)

    steps = 10_000
    max_delta_err = 0.0
    max_hv_err = 0
    counts = {"single": 0, "swap": 0, "family": 0, "family_blocked": 0}

    for step in range(steps):
        prev_total = state.total_cost
        prev_assign = list(state.assignment)
        r = rng.random()

        if r < 0.45:
            counts["single"] += 1
            g = rng.randrange(n_g)
            t_new = rng.randrange(n_t)
            pred_delta = state.delta_move_guest(g, t_new)
            assert state.assignment == prev_assign, f"delta_move_guest mutated at step {step}"
            actual_delta = state.apply_move_guest(g, t_new)
            move_kind = f"single(g={g},t={t_new})"
        elif r < 0.80:
            counts["swap"] += 1
            g1 = rng.randrange(n_g)
            g2 = rng.randrange(n_g)
            pred_delta = state.delta_swap_guests(g1, g2)
            assert state.assignment == prev_assign, f"delta_swap_guests mutated at step {step}"
            actual_delta = state.apply_swap_guests(g1, g2)
            move_kind = f"swap(g1={g1},g2={g2})"
        else:
            counts["family"] += 1
            fam_idx = rng.randrange(n_f)
            t_new = rng.randrange(n_t)
            is_blocked = problem.family_has_frozen[fam_idx]
            pred_delta = state.delta_move_family(fam_idx, t_new)
            assert state.assignment == prev_assign, f"delta_move_family mutated at step {step}"
            actual_delta = state.apply_move_family(fam_idx, t_new)
            if is_blocked:
                counts["family_blocked"] += 1
                assert pred_delta == 0.0
                assert actual_delta == 0.0
                assert state.assignment == prev_assign
            move_kind = f"family(f={fam_idx},t={t_new})"

        diff_from_prev = state.total_cost - prev_total
        d_err = max(abs(pred_delta - actual_delta), abs(pred_delta - diff_from_prev))
        if d_err > max_delta_err:
            max_delta_err = d_err
        assert d_err <= 1e-5, (
            f"Step {step} {move_kind}: pred={pred_delta} actual={actual_delta} diff={diff_from_prev}"
        )

        inc_cb = state.cost_breakdown()
        inc_hv = state.hard_violations_count()
        oracle_cb, oracle_hv, _ = evaluate_full(problem, state.assignment, weights)
        c_err = _assert_breakdown_close(inc_cb, oracle_cb, tol=1e-5, ctx=f"step={step} {move_kind}")
        if c_err > max_cost_err:
            max_cost_err = c_err
        hv_err = abs(inc_hv - oracle_hv)
        if hv_err > max_hv_err:
            max_hv_err = hv_err
        assert hv_err == 0, f"Step {step} {move_kind}: hv inc={inc_hv} != oracle={oracle_hv}"

    assert counts["single"] > 0 and counts["swap"] > 0 and counts["family_blocked"] > 0
    assert len(state.collect_violations()) == len(evaluate_full(problem, state.assignment, weights)[2])
    print(
        f"\n[matrix_1_10k_fuzz] steps={steps} counts={counts} "
        f"max_cost_err={max_cost_err:.3e} max_delta_err={max_delta_err:.3e} max_hv_err={max_hv_err}"
    )


def test_matrix_1_config_validation_and_warmth_bounds() -> None:
    cfg = DEFAULT_CONFIG
    assert cfg.solve_budget_sec <= 9.0
    assert cfg.per_flavor_budget_sec <= 3.0
    assert cfg.per_flavor_budget_sec * 3 <= cfg.solve_budget_sec

    # Roundtrip to_dict -> from_dict preserves core fields and budgets
    rt = SolverConfig.from_dict(cfg.to_dict())
    assert rt.to_dict() == cfg.to_dict()
    assert SolverConfig.from_dict({}).to_dict() == cfg.to_dict()

    # Unknown flavor raises ValueError in effective_weights and solve_single
    with pytest.raises(ValueError, match="Unknown flavor"):
        cfg.effective_weights("nonexistent_flavor")

    venue = _simple_warm_venue()
    tables = compute_table_warmth([Table(id="T1", x=12.0, y=9.0, capacity=4)], venue, cfg)
    guests = [Guest(id="G1", name="Test Guest", family_id="F1", age=30)]
    with pytest.raises(ValueError, match="Unknown flavor"):
        solve_single(guests, tables, venue, config=cfg, flavor="invalid_flavor")

    # Repair-mode effective weight multipliers
    w_base = cfg.effective_weights("fewest_changes", repair_mode=False)
    w_repair = cfg.effective_weights("fewest_changes", repair_mode=True)
    w_override = cfg.effective_weights("comfort", move_penalty_override=50.0)
    assert math.isclose(
        w_repair.move_penalty,
        cfg.repair_default_move_penalty * cfg.repair_fewest_changes_multiplier,
        abs_tol=1e-9,
    )
    assert w_repair.move_penalty > w_base.move_penalty
    assert math.isclose(
        w_override.move_penalty,
        50.0 * cfg.flavors["comfort"].move_penalty,
        abs_tol=1e-9,
    )

    # Warmth config bounds and threshold classification consistency
    wc: WarmthConfig = cfg.warmth
    assert wc.heater_weight > 0.0
    assert wc.door_weight > 0.0
    assert wc.window_weight > 0.0
    assert wc.warm_threshold > wc.draughty_threshold
    assert wc.default_width_m > 0.0
    assert wc.default_height_m > 0.0
    assert classify_zone(wc.warm_threshold, cfg) == "warm"
    assert classify_zone(wc.draughty_threshold, cfg) == "draughty"
    assert classify_zone((wc.warm_threshold + wc.draughty_threshold) / 2.0, cfg) == "neutral"

    # Warmth grid error boundary
    with pytest.raises(ValueError):
        compute_warmth_grid(venue, nx=0, ny=5, config=cfg)
    with pytest.raises(ValueError):
        compute_warmth_grid(venue, nx=5, ny=-1, config=cfg)

    # Exact warmth score monotonicity near heater
    assert warmth_at_point(12.0, 9.0, venue, cfg) > warmth_at_point(20.0, 16.0, venue, cfg)


def test_matrix_1_models_validation_boundaries() -> None:
    # Ensure invalid payloads raise ValueError cleanly (covers models.py validation branches)
    with pytest.raises(ValueError):
        Fixture.from_dict({"id": "F1", "type": "fan", "x": 1.0, "y": 1.0})
    with pytest.raises(ValueError):
        Fixture.from_dict({"id": "F1", "type": "heater", "x": 1.0, "y": 1.0, "weight": True})
    with pytest.raises(ValueError):
        Venue.from_dict({"width_m": -5, "height_m": 10, "aisle_x_min": 2, "aisle_x_max": 4})
    with pytest.raises(ValueError):
        Guest(id="G1", name="Bad Age", family_id="F1", age=130)
    with pytest.raises(ValueError):
        Guest(id="G1", name="Bad Diet", family_id="F1", age=30, diet="keto")
    with pytest.raises(ValueError):
        Table(id="T1", x=0.0, y=0.0, capacity=0)
    with pytest.raises(ValueError):
        Table(id="T1", x=0.0, y=0.0, capacity=4, zone="boiling")


# ---------------------------------------------------------------------------
# #2 Property-based Hypothesis tests
# ---------------------------------------------------------------------------


@st.composite
def _feasible_wedding_instance(
    draw: st.DrawFn,
) -> tuple[list[Guest], list[Table], Venue, int, str]:
    """Generate a guaranteed-feasible small/medium wedding via planted witness."""
    cfg = DEFAULT_CONFIG
    n_tables = draw(st.integers(min_value=2, max_value=5))
    table_caps = [draw(st.integers(min_value=6, max_value=10)) for _ in range(n_tables)]
    max_total_guests = sum(table_caps)
    target_guests = draw(st.integers(min_value=4, max_value=min(30, max_total_guests - 2)))

    # Optionally include 1 draughty door table ONLY when >= 2 tables exist and we keep >= 1 warm/neutral table.
    make_last_draughty = n_tables >= 3 and draw(st.booleans())
    fixtures = [Fixture(id="H1", type="heater", x=6.0, y=9.0, weight=24.0, enabled=True)]
    if make_last_draughty:
        fixtures.append(Fixture(id="D1", type="door", x=22.0, y=9.0, weight=45.0, enabled=True))
    venue = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=fixtures,
    )

    # All non-last tables sit near heater (warm/neutral); last table sits far/by door if draughty.
    raw_tables: list[Table] = []
    acc_flags = [draw(st.booleans()) for _ in range(n_tables)]
    if not any(acc_flags):
        acc_flags[0] = True
    # Ensure at least one non-draughty table is accessible.
    if make_last_draughty and not any(acc_flags[:-1]):
        acc_flags[0] = True

    for i in range(n_tables):
        if make_last_draughty and i == n_tables - 1:
            tx, ty = 22.0, 9.0
        else:
            tx = 4.0 + i * 2.0
            ty = 9.0 + (i % 2) * 1.5
        raw_tables.append(
            Table(
                id=f"T{i + 1:02d}",
                x=tx,
                y=ty,
                capacity=table_caps[i],
                accessible=acc_flags[i],
                near_aisle=acc_flags[i],
            )
        )
    tables = compute_table_warmth(raw_tables, venue, cfg)

    # Planted witness assignment tracks remaining capacity/WC slots per table.
    used_load = [0] * n_tables
    used_wc = [0] * n_tables
    table_members: list[list[int]] = [[] for _ in range(n_tables)]

    guests: list[Guest] = []
    witness_table: list[int] = []
    sides = ("bride", "groom", "both")
    diets = ("veg", "jain", "non_veg")

    fam_counter = 0
    g_counter = 0
    while len(guests) < target_guests:
        remaining = target_guests - len(guests)
        fam_size = draw(st.integers(min_value=1, max_value=min(4, remaining)))
        # Shuffle table preference to diversify witness layout.
        cand_tables = list(range(n_tables))
        # Build family roles: ensure at least 1 adult guardian if any minor exists.
        roles = []
        for pos in range(fam_size):
            want_minor = pos > 0 and draw(st.booleans())
            want_elder = (not want_minor) and draw(st.integers(min_value=0, max_value=4)) == 0
            want_wc = draw(st.integers(min_value=0, max_value=7)) == 0
            roles.append((want_minor, want_elder, want_wc))

        # Place whole family on one feasible witness table if possible, else guest-by-guest.
        fam_id = f"F{fam_counter:02d}"
        fam_counter += 1
        fam_side = draw(st.sampled_from(sides))
        fam_diet = draw(st.sampled_from(diets))

        placed_group = False
        for tidx in cand_tables:
            t = tables[tidx]
            wc_needed = sum(1 for _, _, w in roles if w)
            el_needed = any(e for _, e, _ in roles)
            load_needed = fam_size + wc_needed * cfg.wheelchair_extra_seats
            if used_load[tidx] + load_needed > t.capacity:
                continue
            if wc_needed > 0 and (not t.accessible or used_wc[tidx] + wc_needed > cfg.max_wheelchairs_per_table):
                continue
            if el_needed and t.zone == "draughty":
                continue

            for want_minor, want_elder, want_wc in roles:
                age = (
                    draw(st.integers(min_value=5, max_value=17))
                    if want_minor
                    else (draw(st.integers(min_value=70, max_value=88)) if want_elder else draw(st.integers(min_value=22, max_value=62)))
                )
                g_counter += 1
                g = Guest(
                    id=f"G{g_counter:03d}",
                    name=f"Guest {g_counter}",
                    family_id=fam_id,
                    age=age,
                    is_elder=want_elder,
                    wheelchair=want_wc,
                    side=fam_side,
                    diet=fam_diet,
                )
                idx = len(guests)
                guests.append(g)
                witness_table.append(tidx)
                table_members[tidx].append(idx)
            used_load[tidx] += load_needed
            used_wc[tidx] += wc_needed
            placed_group = True
            break

        if not placed_group:
            # Place a single safe adult onto any table with >= 1 free seat.
            open_idx = next((i for i in range(n_tables) if used_load[i] + 1 <= tables[i].capacity), None)
            if open_idx is None:
                break
            g_counter += 1
            g = Guest(
                id=f"G{g_counter:03d}",
                name=f"Guest {g_counter}",
                family_id=fam_id,
                age=draw(st.integers(min_value=25, max_value=55)),
                side=fam_side,
                diet=fam_diet,
            )
            idx = len(guests)
            guests.append(g)
            witness_table.append(open_idx)
            table_members[open_idx].append(idx)
            used_load[open_idx] += 1

    # Add up to 4 symmetric non-intra-family feuds strictly across different witness tables.
    max_feuds = draw(st.integers(min_value=0, max_value=4))
    feud_candidates = [
        (i, j)
        for i in range(len(guests))
        for j in range(i + 1, len(guests))
        if guests[i].family_id != guests[j].family_id and witness_table[i] != witness_table[j]
    ]
    if feud_candidates and max_feuds > 0:
        chosen_pairs = draw(
            st.lists(
                st.sampled_from(feud_candidates),
                min_size=0,
                max_size=min(max_feuds, len(feud_candidates)),
                unique=True,
            )
        )
        for i, j in chosen_pairs:
            gi, gj = guests[i], guests[j]
            if gj.id not in gi.feud_ids:
                gi.feud_ids.append(gj.id)
            if gi.id not in gj.feud_ids:
                gj.feud_ids.append(gi.id)

    # Confirm planted witness really has 0 hard violations.
    assert _independent_hard_violations(guests, tables, witness_table, cfg) == []

    seed = draw(st.integers(min_value=1, max_value=9999))
    flavor = draw(st.sampled_from(FLAVORS))
    return guests, tables, venue, seed, flavor


@settings(max_examples=30, derandomize=True, deadline=None)
@given(data=_feasible_wedding_instance(), freeze_frac=st.floats(min_value=0.0, max_value=0.5))
def test_matrix_2_hypothesis_feasible_determinism_and_frozen_repair(
    data: tuple[list[Guest], list[Table], Venue, int, str],
    freeze_frac: float,
) -> None:
    guests, tables, venue, seed, flavor = data
    cfg = DEFAULT_CONFIG

    r1 = solve_single(guests, tables, venue, config=cfg, seed=seed, flavor=flavor)
    r2 = solve_single(guests, tables, venue, config=cfg, seed=seed, flavor=flavor)

    # Total function: every guest mapped to a valid table index.
    assert len(r1.table_indices) == len(guests)
    assert all(isinstance(idx, int) and 0 <= idx < len(tables) for idx in r1.table_indices)

    # Hard constraints NEVER violated on feasible instances.
    assert r1.hard_violations == 0, f"seed={seed} flavor={flavor} hv={r1.hard_violations}"
    assert r1.violations_count == 0
    indep = _independent_hard_violations(guests, tables, r1.table_indices, cfg)
    assert indep == [], f"Independent violations on seed={seed} flavor={flavor}: {indep}"

    # Strict determinism for identical seed.
    assert r1.table_indices == r2.table_indices
    assert r1.cost.to_dict() == r2.cost.to_dict()

    # Repair mode with random frozen subset of the solved feasible assignment:
    # frozen guests MUST NEVER move.
    if guests:
        n_freeze = max(1, int(len(guests) * freeze_frac)) if freeze_frac > 0.0 else 0
        rng = random.Random(seed)
        frozen_ids = sorted(rng.sample([g.id for g in guests], n_freeze)) if n_freeze > 0 else []
        base_assign = {g.id: tables[idx].id for g, idx in zip(guests, r1.table_indices)}
        rep = solve_single(
            guests,
            tables,
            venue,
            config=cfg,
            seed=seed,
            flavor=flavor,
            current_assignment=base_assign,
            frozen_ids=frozen_ids,
            repair_mode=True,
        )
        assert len(rep.table_indices) == len(guests)
        assert rep.hard_violations == 0
        rep_indep = _independent_hard_violations(
            guests,
            tables,
            rep.table_indices,
            cfg,
            frozen_ids=set(frozen_ids),
            baseline_assignment=base_assign,
        )
        assert rep_indep == [], f"Repair violations seed={seed}: {rep_indep}"
        plan = materialize_plan(
            rep,
            guests,
            tables,
            venue,
            config=cfg,
            current_assignment=base_assign,
            frozen_ids=frozen_ids,
        )
        assert plan.diff is not None
        assert plan.diff.frozen_moved_count == 0


# ---------------------------------------------------------------------------
# #3 Golden regression snapshot
# ---------------------------------------------------------------------------


def test_matrix_3_golden_regression_snapshot() -> None:
    assert GOLDEN_PATH.exists(), f"Missing golden snapshot at {GOLDEN_PATH}"
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    guests, tables, venue, cfg, _ = _load_scenario("demo_baseline.json")

    seeds_map = golden.get("seeds", golden)
    expected_seeds = (101, 202, 303, 404, 505)
    for seed in expected_seeds:
        seed_key = str(seed)
        assert seed_key in seeds_map, f"Golden snapshot missing seed {seed_key}"
        results = solve_all_flavors(guests, tables, venue, config=cfg, seed=seed)
        for fl in FLAVORS:
            exp = seeds_map[seed_key][fl]
            res = results[fl]
            assert res.hard_violations == exp["hard_violations"], (
                f"seed={seed} flavor={fl}: hv={res.hard_violations} != golden {exp['hard_violations']}"
            )
            assert math.isclose(res.cost.total_cost, exp["total_cost"], abs_tol=1e-2), (
                f"seed={seed} flavor={fl}: total_cost={res.cost.total_cost} != golden {exp['total_cost']}"
            )
            assert math.isclose(res.cost.soft_cost, exp["soft_cost"], abs_tol=1e-2), (
                f"seed={seed} flavor={fl}: soft_cost={res.cost.soft_cost} != golden {exp['soft_cost']}"
            )
            actual_sha = _sha256_table_indices(res.table_indices)
            assert actual_sha == exp["table_indices_sha256"], (
                f"seed={seed} flavor={fl}: sha256={actual_sha} != golden {exp['table_indices_sha256']}"
            )


# ---------------------------------------------------------------------------
# #4 Edge cases + T3 repair edge cases
# ---------------------------------------------------------------------------


def test_matrix_4_zero_elders_and_zero_wheelchairs() -> None:
    venue = _simple_warm_venue()
    tables = compute_table_warmth(
        [
            Table(id="T01", x=6.0, y=9.0, capacity=6, accessible=False),
            Table(id="T02", x=18.0, y=9.0, capacity=6, accessible=False),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    guests = [
        Guest(id=f"G{i}", name=f"Adult {i}", family_id=f"F{i // 2}", age=30 + i)
        for i in range(10)
    ]
    res = solve_single(guests, tables, venue, seed=101, flavor="comfort")
    assert res.hard_violations == 0
    assert res.cost.elder_warmth == 0.0
    assert _independent_hard_violations(guests, tables, res.table_indices, DEFAULT_CONFIG) == []


def test_matrix_4_all_elders_warm_feasible_and_cold_infeasible() -> None:
    # Feasible warm hall: all 10 guests are elders, all tables warm.
    warm_venue = _simple_warm_venue()
    warm_tables = compute_table_warmth(
        [
            Table(id="T01", x=11.0, y=9.0, capacity=6, accessible=True),
            Table(id="T02", x=13.0, y=9.0, capacity=6, accessible=True),
        ],
        warm_venue,
        DEFAULT_CONFIG,
    )
    assert all(t.zone != "draughty" for t in warm_tables)
    elders = [
        Guest(id=f"E{i}", name=f"Elder {i}", family_id=f"FE{i // 2}", age=72 + i)
        for i in range(10)
    ]
    res_ok = solve_single(elders, warm_tables, warm_venue, seed=101, flavor="comfort")
    assert res_ok.hard_violations == 0
    assert _independent_hard_violations(elders, warm_tables, res_ok.table_indices, DEFAULT_CONFIG) == []

    # Infeasible cold hall: all tables draughty, zero heaters.
    cold_venue = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[Fixture(id="D1", type="door", x=12.0, y=9.0, weight=40.0, enabled=True)],
    )
    cold_tables = compute_table_warmth(
        [
            Table(id="T01", x=11.0, y=9.0, capacity=6, accessible=True),
            Table(id="T02", x=13.0, y=9.0, capacity=6, accessible=True),
        ],
        cold_venue,
        DEFAULT_CONFIG,
    )
    assert all(t.zone == "draughty" for t in cold_tables)
    res_bad = solve_single(elders, cold_tables, cold_venue, seed=101, flavor="comfort")
    assert res_bad.hard_violations > 0
    plan_bad = materialize_plan(res_bad, elders, cold_tables, cold_venue)
    report = explain_conflicts(elders, cold_tables, cold_venue, violations=plan_bad.violations)
    assert report.feasible is False
    assert any(c.kind == "elder_draughty" and c.required == 10 and c.available == 0 for c in report.conflicts)
    assert len(report.fixes) >= 2


def test_matrix_4_max_wheelchairs_exact_ceiling_and_overflow() -> None:
    venue = _simple_warm_venue()
    tables = compute_table_warmth(
        [
            Table(id="T01", x=10.0, y=9.0, capacity=10, accessible=True, near_aisle=True),
            Table(id="T02", x=14.0, y=9.0, capacity=10, accessible=True, near_aisle=True),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    # Exact ceiling: 4 WC guests (2 per table) + 12 regular = 4*2 + 12 = 20/20 load (0 free seats!)
    guests_exact = [
        Guest(id=f"WC{i}", name=f"WC {i}", family_id=f"FW{i}", age=45, wheelchair=True)
        for i in range(4)
    ] + [
        Guest(id=f"A{i}", name=f"Adult {i}", family_id=f"FA{i}", age=35)
        for i in range(12)
    ]
    res = solve_single(guests_exact, tables, venue, seed=101, flavor="comfort")
    assert res.hard_violations == 0
    assert _independent_hard_violations(guests_exact, tables, res.table_indices, DEFAULT_CONFIG) == []

    # 5 WC guests on 2 accessible tables -> infeasible, exact WC slot deficit 1.
    guests_over = guests_exact[:11] + [
        Guest(id="WC4", name="WC 4", family_id="FW4", age=50, wheelchair=True)
    ]
    report = explain_conflicts(guests_over, tables, venue)
    assert report.feasible is False
    assert any(c.kind == "wheelchair_slots" and c.required == 5 and c.available == 4 and c.deficit == 1 for c in report.conflicts)
    assert len(report.fixes) >= 2


def test_matrix_4_single_huge_family_larger_than_one_table() -> None:
    venue = _simple_warm_venue()
    tables = compute_table_warmth(
        [
            Table(id="T01", x=10.0, y=9.0, capacity=10, accessible=True),
            Table(id="T02", x=14.0, y=9.0, capacity=10, accessible=True),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    huge_fam = [
        Guest(id=f"H{i}", name=f"BigFam {i}", family_id="F_HUGE", age=25 + i)
        for i in range(14)
    ]
    res = solve_single(huge_fam, tables, venue, seed=101, flavor="family")
    assert res.hard_violations == 0
    assert set(res.table_indices) == {0, 1}
    assert _independent_hard_violations(huge_fam, tables, res.table_indices, DEFAULT_CONFIG) == []


def test_matrix_4_dense_feud_clique_infeasible_with_conflict_report() -> None:
    venue = _simple_warm_venue()
    tables = compute_table_warmth(
        [
            Table(id="T01", x=10.0, y=9.0, capacity=6),
            Table(id="T02", x=12.0, y=9.0, capacity=6),
            Table(id="T03", x=14.0, y=9.0, capacity=6),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    # 5 mutually feuding guests (K5 clique) with only 3 tables -> strictly infeasible.
    gids = [f"Q{i}" for i in range(5)]
    guests = [
        Guest(
            id=gid,
            name=f"Rival {i}",
            family_id=f"FQ{i}",
            age=40 + i,
            feud_ids=[other for other in gids if other != gid],
        )
        for i, gid in enumerate(gids)
    ]
    res = solve_single(guests, tables, venue, seed=101, flavor="comfort")
    assert res.hard_violations > 0
    plan = materialize_plan(res, guests, tables, venue)
    report = explain_conflicts(guests, tables, venue, violations=plan.violations)
    assert report.feasible is False
    assert any(
        c.kind == "feud" and c.required == 5 and c.available == 3 and c.deficit == 2
        for c in report.conflicts
    )
    assert len(report.fixes) >= 2


def test_matrix_4_single_table_and_feud_on_single_table() -> None:
    venue = _simple_warm_venue()
    one_table = compute_table_warmth(
        [Table(id="T01", x=12.0, y=9.0, capacity=6, accessible=True)],
        venue,
        DEFAULT_CONFIG,
    )
    guests = [
        Guest(id="G1", name="Parent", family_id="F1", age=40),
        Guest(id="G2", name="Child", family_id="F1", age=10),
        Guest(id="G3", name="Elder", family_id="F1", age=76),
    ]
    res = solve_single(guests, one_table, venue, seed=101, flavor="comfort")
    assert res.hard_violations == 0
    assert res.table_indices == [0, 0, 0]

    feuding = [
        Guest(id="G1", name="Uncle A", family_id="F1", age=52, feud_ids=["G2"]),
        Guest(id="G2", name="Uncle B", family_id="F2", age=50, feud_ids=["G1"]),
    ]
    res_bad = solve_single(feuding, one_table, venue, seed=101, flavor="comfort")
    assert res_bad.hard_violations > 0
    report = explain_conflicts(feuding, one_table, venue)
    assert report.feasible is False
    assert any(c.kind == "feud" and c.required == 2 and c.available == 1 for c in report.conflicts)
    assert len(report.fixes) >= 2


def test_matrix_4_zero_free_seats_exact_fit() -> None:
    venue = _simple_warm_venue()
    tables = compute_table_warmth(
        [
            Table(id="T01", x=11.0, y=9.0, capacity=6, accessible=True),
            Table(id="T02", x=13.0, y=9.0, capacity=6, accessible=False),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    # 11 guests + 1 wheelchair extra seat = 12/12 exact capacity fit.
    guests = [
        Guest(id="W1", name="Wheelchair User", family_id="F1", age=55, wheelchair=True),
        *[Guest(id=f"A{i}", name=f"Guest {i}", family_id=f"F{i // 2 + 2}", age=32) for i in range(10)],
    ]
    res = solve_single(guests, tables, venue, seed=101, flavor="comfort")
    assert res.hard_violations == 0
    assert _independent_hard_violations(guests, tables, res.table_indices, DEFAULT_CONFIG) == []


def test_matrix_4_empty_guest_list() -> None:
    venue = _simple_warm_venue()
    tables = compute_table_warmth([Table(id="T01", x=12.0, y=9.0, capacity=10)], venue, DEFAULT_CONFIG)

    results = solve_all_flavors([], tables, venue, seed=101)
    assert set(results.keys()) == set(FLAVORS)
    for fl in FLAVORS:
        res = results[fl]
        assert res.table_indices == []
        assert res.hard_violations == 0
        plan = materialize_plan(res, [], tables, venue)
        assert plan.assignment == {}
        assert plan.reasons == {}
        validate_plan_dict(plan.to_dict())

    report = explain_conflicts([], tables, venue)
    assert report.feasible is True
    assert report.hard_violations == 0


def test_matrix_4_duplicate_guest_ids_boundary() -> None:
    """Verify validation boundary catches duplicate guest IDs cleanly."""
    venue = _simple_warm_venue()
    tables = compute_table_warmth([Table(id="T01", x=12.0, y=9.0, capacity=6)], venue, DEFAULT_CONFIG)
    dups = [
        Guest(id="DUP1", name="First", family_id="F1", age=30),
        Guest(id="DUP1", name="Second", family_id="F1", age=32),
    ]
    # Solver boundary must not crash with unhandled exception; backend validation rejects duplicates.
    from backend.lambdas.common import BadRequestError, validate_event_rules

    with pytest.raises(BadRequestError, match="[Dd]uplicate"):
        validate_event_rules(venue, tables, dups)

    res = solve_single(dups, tables, venue, seed=101, flavor="comfort")
    assert len(res.table_indices) == 2


def test_matrix_4_unicode_emoji_and_long_names() -> None:
    venue = _simple_warm_venue()
    tables = compute_table_warmth(
        [
            Table(id="T01", x=10.0, y=9.0, capacity=6, accessible=True),
            Table(id="T02", x=14.0, y=9.0, capacity=6, accessible=True),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    long_name = "Raghavendra " + "Subramanian-" * 11 + "Chakravarty"
    assert len(long_name) >= 120

    guests = [
        Guest(id="U1", name="आर्यन शर्मा", family_id="FU", age=35, relation_note="Brother"),
        Guest(id="U2", name="Zoë Ñañez", family_id="FU", age=74, is_elder=True),
        Guest(id="U3", name="Priya 🎉 Verma", family_id="FU", age=10),
        Guest(id="U4", name=long_name, family_id="FL", age=44, wheelchair=True),
    ]
    res = solve_single(guests, tables, venue, seed=101, flavor="comfort")
    assert res.hard_violations == 0
    plan = materialize_plan(res, guests, tables, venue)
    rt = validate_plan_dict(json.loads(json.dumps(plan.to_dict(), ensure_ascii=False)))
    assert len(rt.assignment) == 4
    assert all(len(rt.reasons[g.id]) >= 1 for g in guests)

    # Also test ripple diff with unicode/long names.
    base_assign = {g.id: "T01" for g in guests[:3]}
    rep = materialize_plan(
        solve_single(
            guests,
            tables,
            venue,
            seed=101,
            current_assignment=base_assign,
            repair_mode=True,
        ),
        guests,
        tables,
        venue,
        current_assignment=base_assign,
        new_guest_ids=["U4"],
    )
    validate_plan_dict(json.loads(json.dumps(rep.to_dict(), ensure_ascii=False)))
    assert rep.diff is not None and "U4" in rep.diff.added_guests


def test_matrix_4_t3_repair_edge_cases() -> None:
    venue = _simple_warm_venue()
    tables = compute_table_warmth(
        [
            Table(id="T01", x=10.0, y=9.0, capacity=6, accessible=True),
            Table(id="T02", x=14.0, y=9.0, capacity=6, accessible=False),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    # Base: 4 guests at T01, 4 guests at T02 (4 free seats total).
    base_guests = [
        Guest(id=f"B{i}", name=f"Base {i}", family_id=f"FB{i // 2}", age=35 + i)
        for i in range(8)
    ]
    base_assign = {g.id: ("T01" if i < 4 else "T02") for i, g in enumerate(base_guests)}

    # (a) Late family bigger than free seats (5 new > 4 free) -> infeasible + conflict report
    too_big_late = [
        Guest(id=f"L_BIG_{i}", name=f"Late {i}", family_id="F_BIG", age=30 + i, is_late_rsvp=True)
        for i in range(5)
    ]
    res_big = solve_single(
        base_guests + too_big_late,
        tables,
        venue,
        seed=101,
        flavor="fewest_changes",
        current_assignment=base_assign,
        repair_mode=True,
    )
    assert res_big.hard_violations > 0
    rep_big = explain_conflicts(base_guests + too_big_late, tables, venue)
    assert rep_big.feasible is False
    assert any(c.kind == "capacity" and c.required == 13 and c.available == 12 and c.deficit == 1 for c in rep_big.conflicts)
    assert len(rep_big.fixes) >= 2

    # (b) All neighbors frozen on T01 (4 frozen at T01), late WC + elder family (2 guests = 3 seats)
    # T01 has only 2 free seats (cannot fit WC+elder = 3 seats) and T02 is inaccessible; verify 0 frozen moved!
    frozen_t01 = [g.id for g in base_guests[:4]]
    late_wc_elder = [
        Guest(id="LW1", name="Late WC Elder", family_id="F_LWE", age=78, wheelchair=True, is_late_rsvp=True),
        Guest(id="LW2", name="Late Caregiver", family_id="F_LWE", age=42, is_late_rsvp=True),
    ]
    res_frozen = solve_single(
        base_guests + late_wc_elder,
        tables,
        venue,
        seed=101,
        flavor="fewest_changes",
        current_assignment=base_assign,
        frozen_ids=frozen_t01,
        repair_mode=True,
    )
    for idx, g in enumerate(base_guests[:4]):
        assert tables[res_frozen.table_indices[idx]].id == base_assign[g.id], (
            f"Frozen guest {g.id} moved when all neighbors were frozen!"
        )

    # (c) Feasible late family with wheelchair user & elder + feud with an existing guest at T01
    tables_wide = compute_table_warmth(
        [
            Table(id="T01", x=10.0, y=9.0, capacity=8, accessible=True),
            Table(id="T02", x=14.0, y=9.0, capacity=8, accessible=True),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    base_feud_guests = [Guest.from_dict(g.to_dict()) for g in base_guests]
    base_feud_guests[0].feud_ids = ["L_FEUD_1"]
    late_special = [
        Guest(
            id="L_FEUD_1",
            name="Late Elder WC",
            family_id="F_SPEC",
            age=75,
            wheelchair=True,
            feud_ids=["B0"],
            is_late_rsvp=True,
        ),
        Guest(id="L_FEUD_2", name="Late Adult", family_id="F_SPEC", age=40, is_late_rsvp=True),
    ]
    res_spec = solve_single(
        base_feud_guests + late_special,
        tables_wide,
        venue,
        seed=101,
        flavor="fewest_changes",
        current_assignment=base_assign,
        frozen_ids=frozen_t01,
        repair_mode=True,
    )
    assert res_spec.hard_violations == 0
    assert _independent_hard_violations(
        base_feud_guests + late_special,
        tables_wide,
        res_spec.table_indices,
        DEFAULT_CONFIG,
        frozen_ids=set(frozen_t01),
        baseline_assignment=base_assign,
    ) == []


def test_matrix_4_demo_f_late_demo_ripple_check() -> None:
    """Verify F_LATE_DEMO (5 guests) repair ripple on demo_baseline.json with 40 frozen guests."""
    base_guests, tables, venue, cfg, late_rsvp = _load_scenario("demo_baseline.json")
    assert len(late_rsvp) == 5
    assert {g.family_id for g in late_rsvp} == {"F_LATE_DEMO"}

    base_res = solve_single(base_guests, tables, venue, config=cfg, seed=101, flavor="comfort")
    assert base_res.hard_violations == 0
    base_assign = {g.id: tables[idx].id for g, idx in zip(base_guests, base_res.table_indices)}
    frozen_ids = [g.id for g in base_guests[:40]]

    combined = base_guests + late_rsvp
    results = solve_all_flavors(
        combined,
        tables,
        venue,
        config=cfg,
        seed=101,
        current_assignment=base_assign,
        frozen_ids=frozen_ids,
        repair_mode=True,
    )
    moves_by_flavor: dict[str, int] = {}
    for fl in FLAVORS:
        res = results[fl]
        assert res.hard_violations == 0
        plan = materialize_plan(
            res,
            combined,
            tables,
            venue,
            config=cfg,
            current_assignment=base_assign,
            frozen_ids=frozen_ids,
            new_guest_ids=[g.id for g in late_rsvp],
        )
        assert plan.diff is not None
        assert plan.diff.frozen_moved_count == 0
        moves_by_flavor[fl] = plan.diff.moved_count

    assert 0 <= moves_by_flavor["fewest_changes"] <= cfg.repair_max_moves_family_5
    print(f"\n[matrix_4_demo_ripple] F_LATE_DEMO moved_count={moves_by_flavor}")


# ---------------------------------------------------------------------------
# #5 Scale / perf matrix + payload limits + T4 conflict auto-apply
# ---------------------------------------------------------------------------


def _generate_scale_instance(
    n_guests: int,
    table_size: int,
    seed: int = 777,
) -> tuple[list[Guest], list[Table], Venue]:
    """Deterministic feasible wedding instance generator for scale benchmarking."""
    rng = random.Random(seed + n_guests * 31 + table_size)
    wc_count = max(2, n_guests // 65)
    elder_count = max(4, n_guests // 28)
    min_seats = n_guests + wc_count * DEFAULT_CONFIG.wheelchair_extra_seats + max(table_size, n_guests // 18)
    n_tables = math.ceil(min_seats / table_size)

    width_m = max(24.0, math.ceil(n_tables / 6) * 3.8 + 4.0)
    height_m = 18.0
    aisle_mid = width_m / 2.0

    # Place 2 strong heaters symmetrically in interior + 2 doors + 2 windows on edges.
    fixtures = [
        Fixture(id="H1", type="heater", x=width_m * 0.30, y=9.0, weight=28.0, enabled=True),
        Fixture(id="H2", type="heater", x=width_m * 0.70, y=9.0, weight=28.0, enabled=True),
        Fixture(id="D1", type="door", x=0.5, y=9.0, weight=8.0, enabled=True),
        Fixture(id="D2", type="door", x=width_m - 0.5, y=9.0, weight=8.0, enabled=True),
        Fixture(id="W1", type="window", x=width_m * 0.25, y=0.5, weight=4.0, enabled=True),
        Fixture(id="W2", type="window", x=width_m * 0.75, y=17.5, weight=4.0, enabled=True),
    ]
    venue = Venue(
        width_m=width_m,
        height_m=height_m,
        aisle_x_min=aisle_mid - 1.5,
        aisle_x_max=aisle_mid + 1.5,
        fixtures=fixtures,
    )

    cols = math.ceil(math.sqrt(n_tables * (width_m / height_m)))
    rows = math.ceil(n_tables / cols)
    x_step = (width_m - 4.0) / max(1, cols - 1) if cols > 1 else 0.0
    y_step = (height_m - 4.0) / max(1, rows - 1) if rows > 1 else 0.0

    raw_tables: list[Table] = []
    for i in range(n_tables):
        r, c = divmod(i, cols)
        tx = 2.0 + c * x_step if cols > 1 else aisle_mid
        ty = 2.0 + r * y_step if rows > 1 else 9.0
        raw_tables.append(Table(id=f"T{i + 1:02d}", x=round(tx, 2), y=round(ty, 2), capacity=table_size))

    tables = compute_table_warmth(raw_tables, venue, DEFAULT_CONFIG)
    # Mark closest non-draughty tables to aisle as accessible (with headroom for WC count).
    need_acc = math.ceil(wc_count / DEFAULT_CONFIG.max_wheelchairs_per_table) + 2
    acc_order = sorted(
        tables,
        key=lambda t: (0 if t.zone != "draughty" else 1, abs(t.x - aisle_mid), t.id),
    )
    acc_ids = {t.id for t in acc_order[: min(need_acc, len(tables))]}
    for t in tables:
        if t.id in acc_ids:
            t.accessible = True
            t.near_aisle = True

    guests: list[Guest] = []
    sides = ("bride", "groom", "both")
    diets = ("veg", "jain", "non_veg")
    fam_idx = 0
    g_idx = 0
    max_fam = max(2, min(5, table_size - 1))
    while len(guests) < n_guests:
        fsize = rng.randint(2, max_fam) if n_guests - len(guests) >= 2 else 1
        fsize = min(fsize, n_guests - len(guests))
        fam_id = f"F{fam_idx:03d}"
        fam_idx += 1
        side = rng.choice(sides)
        diet = rng.choice(diets)
        fgroup = f"FG{rng.randint(0, 7)}" if rng.random() < 0.25 else None
        for pos in range(fsize):
            g_idx += 1
            if pos > 0 and rng.random() < 0.08:
                age = rng.randint(6, 16)
            else:
                age = rng.randint(22, 65)
            guests.append(
                Guest(
                    id=f"G{g_idx:04d}",
                    name=f"Guest {g_idx}",
                    family_id=fam_id,
                    age=age,
                    side=side,
                    diet=diet,
                    friend_group=fgroup,
                )
            )

    # Assign elders and wheelchairs across distinct adults.
    adults = [g for g in guests if not g.is_minor]
    elder_picks = rng.sample(adults, min(elder_count, len(adults)))
    for g in elder_picks:
        g.age = rng.randint(71, 86)
        g.is_elder = True
        g.elder_priority = g.age

    wc_picks = rng.sample(adults, min(wc_count, len(adults)))
    for g in wc_picks:
        g.wheelchair = True
        if g.is_elder:
            g.elder_priority = g.age + 15

    # Add 5 symmetric cross-family feud pairs.
    for _ in range(5):
        a, b = rng.sample(adults, 2)
        if a.family_id != b.family_id and b.id not in a.feud_ids:
            a.feud_ids.append(b.id)
            b.feud_ids.append(a.id)

    return guests, tables, venue


@pytest.mark.parametrize("n_guests", [100, 250, 400, 500])
@pytest.mark.parametrize("table_size", [8, 10, 12])
def test_matrix_5_scale_perf_and_payload_limits(n_guests: int, table_size: int) -> None:
    cfg = DEFAULT_CONFIG
    guests, tables, venue = _generate_scale_instance(n_guests, table_size)

    # Pre-check generated instance is mathematically feasible via conflict explainer.
    pre_report = explain_conflicts(guests, tables, venue, config=cfg)
    assert pre_report.feasible is True, f"Generated {n_guests}x{table_size} infeasible: {pre_report.conflicts}"

    t0 = time.perf_counter()
    results = solve_all_flavors(guests, tables, venue, config=cfg, seed=101)
    wall_sec = time.perf_counter() - t0

    assert wall_sec <= cfg.solve_budget_sec, (
        f"Scale {n_guests}x{table_size} exceeded budget: {wall_sec:.3f}s > {cfg.solve_budget_sec}s"
    )
    for fl in FLAVORS:
        res = results[fl]
        assert res.hard_violations == 0, f"Scale {n_guests}x{table_size} {fl}: hv={res.hard_violations}"
        assert _independent_hard_violations(guests, tables, res.table_indices, cfg) == []

    # Compact Express Step Functions payload check (< 256 KB)
    compact_guests = [
        {"id": g.id, "family_id": g.family_id, "age": g.age, "e": int(g.is_elder), "w": int(g.wheelchair), "m": int(g.is_minor), "s": g.side[0], "d": g.diet[0], "f": g.feud_ids}
        for g in guests
    ]
    compact_tables = [
        {"id": t.id, "x": t.x, "y": t.y, "cap": t.capacity, "acc": int(t.accessible), "z": t.zone[0], "w": round(t.warmth, 3)}
        for t in tables
    ]
    sfn_payload = {
        "event_id": f"scale-{n_guests}-{table_size}",
        "venue": venue.to_dict(),
        "tables": compact_tables,
        "guests_meta": compact_guests,
        "map_results": [
            {"seed": 101, "results": {fl: results[fl].to_dict() for fl in FLAVORS}}
        ],
    }
    sfn_bytes = _json_bytes(sfn_payload)
    assert sfn_bytes < STEP_FUNCTIONS_EXPRESS_LIMIT, (
        f"SFN payload {n_guests}x{table_size}: {sfn_bytes} >= {STEP_FUNCTIONS_EXPRESS_LIMIT}"
    )

    # DynamoDB plan item size check (< 400 KB)
    plan = materialize_plan(results["comfort"], guests, tables, venue, config=cfg)
    ddb_bytes = _json_bytes({"PK": "EVENT#scale", "SK": "plan#1#comfort", **plan.to_dict()})
    assert ddb_bytes < DYNAMODB_ITEM_LIMIT, (
        f"DDB item {n_guests}x{table_size}: {ddb_bytes} >= {DYNAMODB_ITEM_LIMIT}"
    )
    print(
        f"\n[matrix_5_scale] {n_guests}x{table_size} tables={len(tables)} wall={wall_sec:.3f}s "
        f"sfn={sfn_bytes:,}B ddb={ddb_bytes:,}B"
    )


def test_matrix_5_t4_conflict_auto_apply_heater_off() -> None:
    guests, tables, venue, cfg, _ = _load_scenario("demo_heater_off.json")
    non_draughty_seats = sum(t.capacity for t in tables if t.zone != "draughty")
    elder_count = sum(1 for g in guests if g.is_elder)

    res_bad = solve_single(guests, tables, venue, config=cfg, seed=101, flavor="comfort")
    assert res_bad.hard_violations > 0
    plan_bad = materialize_plan(res_bad, guests, tables, venue, config=cfg)
    report: ConflictReport = explain_conflicts(guests, tables, venue, violations=plan_bad.violations, config=cfg)
    assert report.feasible is False
    assert any(
        c.kind == "elder_draughty" and c.required == elder_count and c.available == non_draughty_seats
        for c in report.conflicts
    )
    assert len(report.fixes) >= 2

    top_fix = report.fixes[0]
    g2, t2, v2, c2 = _apply_conflict_fix(top_fix, guests, tables, venue, cfg)
    res_fixed = solve_single(g2, t2, v2, config=c2, seed=101, flavor="comfort")
    assert res_fixed.hard_violations == 0, (
        f"Applying #1 fix ({top_fix.id} / {top_fix.action_type}) left hv={res_fixed.hard_violations}"
    )
    assert _independent_hard_violations(g2, t2, res_fixed.table_indices, c2) == []
    print(f"\n[matrix_5_t4] heater_off top_fix={top_fix.id} ({top_fix.action_type}) -> hv=0")


def test_matrix_5_t4_conflict_auto_apply_wc_shortage() -> None:
    venue = _simple_warm_venue()
    tables = compute_table_warmth(
        [
            Table(id="T01", x=10.0, y=9.0, capacity=10, accessible=True, near_aisle=True),
            Table(id="T02", x=14.0, y=9.0, capacity=10, accessible=False, near_aisle=True),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    guests = [
        Guest(id=f"WC{i}", name=f"WC {i}", family_id=f"FW{i}", age=45, wheelchair=True)
        for i in range(4)
    ] + [
        Guest(id=f"A{i}", name=f"Adult {i}", family_id=f"FA{i}", age=32)
        for i in range(6)
    ]
    res_bad = solve_single(guests, tables, venue, seed=101, flavor="comfort")
    assert res_bad.hard_violations > 0
    plan_bad = materialize_plan(res_bad, guests, tables, venue)
    report = explain_conflicts(guests, tables, venue, violations=plan_bad.violations)
    assert report.feasible is False
    assert any(c.kind == "wheelchair_slots" and c.required == 4 and c.available == 2 and c.deficit == 2 for c in report.conflicts)
    assert len(report.fixes) >= 2

    top_fix = report.fixes[0]
    g2, t2, v2, c2 = _apply_conflict_fix(top_fix, guests, tables, venue, DEFAULT_CONFIG)
    res_fixed = solve_single(g2, t2, v2, config=c2, seed=101, flavor="comfort")
    assert res_fixed.hard_violations == 0, (
        f"Applying #1 WC fix ({top_fix.id} / {top_fix.action_type}) left hv={res_fixed.hard_violations}"
    )
    assert _independent_hard_violations(g2, t2, res_fixed.table_indices, c2) == []
    print(f"\n[matrix_5_t4] wc_shortage top_fix={top_fix.id} ({top_fix.action_type}) -> hv=0")


def test_matrix_5_t4_conflict_auto_apply_capacity_shortage() -> None:
    venue = _simple_warm_venue()
    tables = compute_table_warmth(
        [
            Table(id="T01", x=10.0, y=9.0, capacity=10, accessible=True, near_aisle=True),
            Table(id="T02", x=14.0, y=9.0, capacity=10, accessible=False, near_aisle=True),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    # 25 guests across 20 seats -> capacity deficit = 5.
    guests = [
        Guest(id=f"C{i}", name=f"Cap Guest {i}", family_id=f"FC{i // 3}", age=30 + (i % 20))
        for i in range(25)
    ]
    res_bad = solve_single(guests, tables, venue, seed=101, flavor="comfort")
    assert res_bad.hard_violations > 0
    plan_bad = materialize_plan(res_bad, guests, tables, venue)
    report = explain_conflicts(guests, tables, venue, violations=plan_bad.violations)
    assert report.feasible is False
    assert any(c.kind == "capacity" and c.required == 25 and c.available == 20 and c.deficit == 5 for c in report.conflicts)
    assert len(report.fixes) >= 2

    top_fix = report.fixes[0]
    g2, t2, v2, c2 = _apply_conflict_fix(top_fix, guests, tables, venue, DEFAULT_CONFIG)
    res_fixed = solve_single(g2, t2, v2, config=c2, seed=101, flavor="comfort")
    assert res_fixed.hard_violations == 0, (
        f"Applying #1 cap fix ({top_fix.id} / {top_fix.action_type}) left hv={res_fixed.hard_violations}"
    )
    assert _independent_hard_violations(g2, t2, res_fixed.table_indices, c2) == []
    print(f"\n[matrix_5_t4] capacity_shortage top_fix={top_fix.id} ({top_fix.action_type}) -> hv=0")


def test_matrix_5_conflict_extra_branches_for_coverage() -> None:
    """Cover minor-without-guardian, WC-elder overlap, frozen conflict, and advisory elder warmth."""
    venue = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[
            Fixture(id="H1", type="heater", x=6.0, y=9.0, weight=10.0, enabled=True),
            Fixture(id="D1", type="door", x=18.0, y=9.0, weight=20.0, enabled=True),
        ],
    )
    tables = compute_table_warmth(
        [
            Table(id="T01", x=6.0, y=9.0, capacity=6, accessible=False, near_aisle=False),
            Table(id="T02", x=18.0, y=9.0, capacity=6, accessible=True, near_aisle=True),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    # (a) Minor-only guest list
    minors_only = [Guest(id="M1", name="Kid", family_id="FM", age=8)]
    r_minor = explain_conflicts(minors_only, tables, venue)
    assert r_minor.feasible is False
    assert any(c.kind == "minor_without_guardian" for c in r_minor.conflicts)

    # (b) WC-elder overlap: T01 non-draughty non-accessible, T02 draughty accessible.
    wc_elder = [
        Guest(id="WE1", name="Elder WC", family_id="FWE", age=78, wheelchair=True),
        Guest(id="A1", name="Adult", family_id="FWE", age=40),
    ]
    r_overlap = explain_conflicts(wc_elder, tables, venue)
    assert r_overlap.feasible is False
    assert any(c.kind == "wheelchair_elder_overlap" for c in r_overlap.conflicts)

    # (c) Frozen conflict: elder locked onto draughty T02 + feud pair locked together.
    frozen_bad = [
        Guest(id="FZ1", name="Frozen A", family_id="FF1", age=75, feud_ids=["FZ2"]),
        Guest(id="FZ2", name="Frozen B", family_id="FF2", age=45, feud_ids=["FZ1"]),
    ]
    r_frozen = explain_conflicts(
        frozen_bad,
        tables,
        venue,
        frozen_ids=["FZ1", "FZ2"],
        current_assignment={"FZ1": "T02", "FZ2": "T02"},
    )
    assert r_frozen.feasible is False
    assert any(c.kind == "frozen_conflict" for c in r_frozen.conflicts)
    assert any(f.params.get("rule") == "frozen_moved" for f in r_frozen.fixes)

    # (d) Self-feud, 2-table odd feud cycle (triangle), single disabled heater, frozen WC/overcap/minor-trapped,
    # and insufficient guardian count relative to table capacity.
    self_feud_guests = [
        Guest(id="SF1", name="Self Feuder", family_id="FSF", age=40, feud_ids=["SF1"]),
    ]
    r_self = explain_conflicts(self_feud_guests, tables, venue)
    assert r_self.feasible is False and any(c.kind == "feud" for c in r_self.conflicts)

    tri_ids = ["TR0", "TR1", "TR2"]
    tri_guests = [
        Guest(id=gid, name=f"Tri {i}", family_id=f"FT{i}", age=35, feud_ids=[x for x in tri_ids if x != gid])
        for i, gid in enumerate(tri_ids)
    ]
    r_tri = explain_conflicts(tri_guests, tables, venue)
    assert r_tri.feasible is False and any(c.kind == "feud" for c in r_tri.conflicts)

    off_one_venue = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[
            Fixture(id="H_ONE", type="heater", x=6.0, y=9.0, weight=10.0, enabled=False),
            Fixture(id="D_BIG", type="door", x=12.0, y=9.0, weight=40.0, enabled=True),
        ],
    )
    one_eld = [Guest(id="EO1", name="Elder", family_id="FEO", age=78)]
    r_one_h = explain_conflicts(one_eld, tables, off_one_venue)
    assert r_one_h.feasible is False
    assert any(f.params.get("fixture_ids") == ["H_ONE"] for f in r_one_h.fixes)

    # Insufficient guardians: 1 adult + 6 minors on 4-seat tables -> ceil(6/3)=2 > 1 guardian.
    small_tables = compute_table_warmth([Table(id="S1", x=6.0, y=9.0, capacity=4)], venue, DEFAULT_CONFIG)
    many_minors = [Guest(id="GD1", name="Guard", family_id="FG", age=40)] + [
        Guest(id=f"MN{i}", name=f"Minor {i}", family_id="FM_NO_GUARD", age=9) for i in range(6)
    ]
    r_guard = explain_conflicts(many_minors, small_tables, venue)
    assert r_guard.feasible is False
    assert any(c.kind == "minor_without_guardian" for c in r_guard.conflicts)
    assert any(c.kind == "minor_without_guardian_family" for c in r_guard.conflicts)

    # Frozen over-capacity, frozen WC over-limit, frozen WC on inaccessible, frozen minor trapped, unknown table.
    tiny_tables = compute_table_warmth(
        [
            Table(id="TINY1", x=6.0, y=9.0, capacity=2, accessible=False),
            Table(id="TINY2", x=12.0, y=9.0, capacity=2, accessible=True),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    fz_heavy = [
        Guest(id="FH1", name="WC1", family_id="FFH1", age=40, wheelchair=True),
        Guest(id="FH2", name="WC2", family_id="FFH2", age=41, wheelchair=True),
        Guest(id="FH3", name="WC3", family_id="FFH3", age=42, wheelchair=True),
        Guest(id="FH4", name="Kid", family_id="FFH4", age=8),
        Guest(id="FH5", name="Kid2", family_id="FFH5", age=9),
        Guest(id="FH6", name="Ghost", family_id="FFH6", age=30),
    ]
    r_fz_heavy = explain_conflicts(
        fz_heavy,
        tiny_tables,
        venue,
        frozen_ids=[g.id for g in fz_heavy],
        current_assignment={
            "FH1": "TINY2",
            "FH2": "TINY2",
            "FH3": "TINY2",
            "FH4": "TINY1",
            "FH5": "TINY1",
            "FH6": "MISSING_TABLE",
        },
    )
    assert r_fz_heavy.feasible is False
    assert any(c.kind == "frozen_conflict" for c in r_fz_heavy.conflicts)

    # Advisory warm_deficit on a feasible plan (all tables neutral, 1 elder).
    neutral_venue = Venue(width_m=24.0, height_m=18.0, aisle_x_min=10.5, aisle_x_max=13.5, fixtures=[])
    neutral_tables = compute_table_warmth([Table(id="N1", x=12.0, y=9.0, capacity=6)], neutral_venue, DEFAULT_CONFIG)
    r_adv = explain_conflicts([Guest(id="EL1", name="Elder Neutral", family_id="FN", age=75)], neutral_tables, neutral_venue)
    assert r_adv.feasible is True
    assert any(c.kind == "elder_warmth" for c in r_adv.conflicts)
    assert "neutral" in r_adv.summary.lower()

    # Pass through synthetic solver Violation not otherwise detected arithmetically.
    from solver.models import Violation

    r_pass = explain_conflicts(
        [Guest(id="P1", name="Plain", family_id="FP", age=30)],
        neutral_tables,
        neutral_venue,
        violations=[Violation(kind="frozen_moved", table_id="N1", guest_ids=["P1"], message="synthetic frozen move")],
    )
    assert r_pass.feasible is False
    assert any(c.kind == "frozen_moved" for c in r_pass.conflicts)


def test_matrix_5_explain_and_models_branches_for_coverage() -> None:
    """Exercise explain.py edge/reason/ripple branches and models.py error branches."""
    from solver.explain import build_reasons, compute_ripple_diff
    from solver.models import (
        CompactPlanResult,
        ConflictFix,
        ConflictItem,
        GuestMove,
        PlanResult,
        RepairRequest,
        RepairResponse,
        RippleDiff,
        Violation,
    )

    venue = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[
            Fixture(id="H1", type="heater", x=6.0, y=9.0, weight=12.0, enabled=True),
            Fixture(id="D1", type="door", x=18.0, y=9.0, weight=15.0, enabled=True),
        ],
    )
    tables = compute_table_warmth(
        [
            Table(id="T_WARM", x=6.0, y=9.0, capacity=6, accessible=True, near_aisle=True),
            Table(id="T_COLD", x=18.0, y=9.0, capacity=6, accessible=False, near_aisle=False),
            Table(id="T_SOLO", x=12.0, y=9.0, capacity=6, accessible=False, near_aisle=False),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    g_el = Guest(id="E1", name="Nani Devi", family_id="F1", age=78, relation_note="Nani", friend_group="chai")
    g_wc = Guest(id="W1", name="WC Guest", family_id="F1", age=45, wheelchair=True, feud_ids=["X1"])
    g_mn = Guest(id="M1", name="Minor", family_id="F1", age=10, friend_group="chai")
    g_rv = Guest(id="X1", name="Rival", family_id="F2", age=46, feud_ids=["W1"], relation_note="Very Long Uncle Relation Description Here")
    g_un = Guest(id="UN1", name="Unseated", family_id="F3", age=30)
    g_bad_t = Guest(id="BT1", name="BadTable", family_id="F4", age=30)
    guests = [g_el, g_wc, g_mn, g_rv, g_un, g_bad_t]

    # Put elder on draughty, WC on inaccessible, rival with WC (conflict), minor alone without guardian.
    bad_assign = {"E1": "T_COLD", "W1": "T_COLD", "M1": "T_SOLO", "X1": "T_COLD", "BT1": "NO_SUCH_T"}
    base_assign = {"E1": "T_WARM", "W1": "T_WARM", "M1": "T_WARM", "X1": "T_WARM", "BT1": "T_WARM"}
    reasons = build_reasons(
        guests,
        tables,
        venue,
        bad_assign,
        baseline_assignment=base_assign,
        frozen_ids=["E1"],
    )
    assert any("draughty" in s.lower() for s in reasons["E1"])
    assert any("frozen" in s.lower() or "freeze" in s.lower() for s in reasons["E1"])
    assert any("not wheelchair-accessible" in s.lower() for s in reasons["W1"])
    assert any("conflict" in s.lower() for s in reasons["W1"])
    assert any("no adult guardian" in s.lower() for s in reasons["M1"])
    assert "No table currently assigned" in reasons["UN1"][0]
    assert "unavailable" in reasons["BT1"][0]

    # Exercise positive move reasons (WC -> accessible, elder -> warm, feud separation, family move, balance).
    good_assign = {"E1": "T_WARM", "W1": "T_WARM", "M1": "T_WARM", "X1": "T_COLD"}
    prev_assign = {"E1": "T_COLD", "W1": "T_COLD", "M1": "T_COLD", "X1": "T_COLD"}
    good_reasons = build_reasons(
        [g_el, g_wc, g_mn, g_rv],
        tables,
        venue,
        good_assign,
        baseline_assignment=prev_assign,
        frozen_ids=[],
    )
    assert any("warm" in s.lower() for s in good_reasons["E1"])
    assert any("wheelchair" in s.lower() for s in good_reasons["W1"])

    # Empty-fixture venue covers neutral/warm reason lines without nearest fixture.
    no_fix_venue = Venue(width_m=24.0, height_m=18.0, aisle_x_min=10.5, aisle_x_max=13.5, fixtures=[])
    no_fix_reasons = build_reasons([g_el], [Table(id="TW", x=6.0, y=9.0, capacity=6, zone="warm")], no_fix_venue, {"E1": "TW"})
    assert no_fix_reasons["E1"]

    # Ripple diff covering frozen moved, arriving elder/WC/family, multi-hop ripple, and fallback reasons.
    arr_el = Guest(id="AE", name="Pooja Sharma", family_id="FA", age=74, is_late_rsvp=True)
    arr_wc = Guest(id="AW", name="Karan Patel", family_id="FA", age=44, wheelchair=True, is_late_rsvp=True)
    arr_f1 = Guest(id="AF1", name="Amit Verma", family_id="FB", age=35, is_late_rsvp=True)
    arr_f2 = Guest(id="AF2", name="Neha Verma", family_id="FB", age=33, is_late_rsvp=True)
    mover1 = Guest(id="MV1", name="Mover One", family_id="FM1", age=30)
    mover2 = Guest(id="MV2", name="Mover Two", family_id="FM2", age=31)
    mover3 = Guest(id="MV3", name="Mover Three", family_id="FM3", age=32)
    diff = compute_ripple_diff(
        guests=[arr_el, arr_wc, arr_f1, arr_f2, mover1, mover2, mover3],
        current_assignment={"MV1": "T_WARM", "MV2": "T_COLD", "MV3": "T_WARM"},
        new_assignment={
            "AE": "T_WARM",
            "AW": "T_WARM",
            "AF1": "T_COLD",
            "AF2": "T_COLD",
            "MV1": "T_COLD",
            "MV2": "T_EXTRA",
            "MV3": "T_EXTRA",
        },
        frozen_ids=["MV3"],
        new_guest_ids=["AE", "AW", "AF1", "AF2"],
        tables=tables,
    )
    assert diff.frozen_moved_count == 1
    assert diff.moved_count == 3
    by_id = {m.guest_id: m.reason for m in diff.moved_guests}
    assert "freeze" in by_id["MV3"].lower()
    assert "elder" in by_id["MV1"].lower()
    assert "family" in by_id["MV2"].lower()

    # materialize_plan error guards
    bad_compact = CompactPlanResult(
        flavor="comfort",
        flavor_label="Comfort-first",
        seed=1,
        table_indices=[0, 1],
        hard_violations=0,
        violations_count=0,
        cost=CostBreakdown(hard_cost=0.0, soft_cost=0.0, total_cost=0.0),
        elapsed_sec=0.0,
        iterations=0,
    )
    with pytest.raises(ValueError, match="length"):
        materialize_plan(bad_compact, [g_el], tables, venue)
    with pytest.raises(ValueError, match="out of range"):
        materialize_plan(bad_compact, [g_el, g_wc][:2], [tables[0]], venue)

    # CompactPlanResult & model validation error paths
    valid_compact = CompactPlanResult.from_dict(bad_compact.to_dict())
    assert valid_compact.to_dict() == bad_compact.to_dict()
    for bad_fn in (
        lambda: CompactPlanResult.from_dict({**bad_compact.to_dict(), "flavor": "bad"}),
        lambda: CompactPlanResult.from_dict({**bad_compact.to_dict(), "table_indices": [True]}),
        lambda: Violation.from_dict({"kind": "bad", "table_id": None, "guest_ids": [], "message": "x"}),
        lambda: Violation.from_dict({"kind": "feud", "table_id": 123, "guest_ids": [], "message": "x"}),
        lambda: Violation.from_dict({"kind": "feud", "table_id": None, "guest_ids": [1], "message": "x"}),
        lambda: GuestMove.from_dict({"guest_id": "G1", "name": "A", "from_table": 1, "to_table": "T1", "is_new": False, "reason": "r"}),
        lambda: RippleDiff.from_dict({"added_guests": [1], "moved_guests": [], "moved_count": 0, "frozen_moved_count": 0, "frozen_count": 0}),
        lambda: RippleDiff.from_dict({"added_guests": [], "moved_guests": "bad", "moved_count": 0, "frozen_moved_count": 0, "frozen_count": 0}),
        lambda: ConflictFix.from_dict({"id": "1", "title": "t", "description": "d", "impact": "i", "action_type": "invalid", "params": {}}),
        lambda: ConflictFix.from_dict({"id": "1", "title": "t", "description": "d", "impact": "i", "action_type": "add_table", "params": []}),
        lambda: ConflictReport.from_dict({"feasible": False, "hard_violations": 1, "summary": "s", "conflicts": "x", "fixes": []}),
        lambda: PlanResult.from_dict({"flavor": "nope", "flavor_label": "x", "seed": 1, "assignment": {}, "cost": {"hard_cost": 0, "soft_cost": 0, "total_cost": 0}, "elapsed_sec": 0, "iterations": 0}),
        lambda: RepairRequest.from_dict({"event_id": "e", "base_flavor": "bad", "new_guests": [g_el.to_dict()]}),
        lambda: RepairRequest.from_dict({"event_id": "e", "new_guests": []}),
        lambda: RepairRequest.from_dict({"event_id": "e", "new_guests": [g_el.to_dict()], "frozen_ids": [1]}),
        lambda: RepairRequest.from_dict({"event_id": "e", "new_guests": [g_el.to_dict()], "base_version": 0}),
        lambda: RepairRequest.from_dict({"event_id": "e", "new_guests": [g_el.to_dict()], "move_penalty": -1}),
        lambda: RepairRequest.from_dict({"event_id": "e", "new_guests": [g_el.to_dict()], "seed": True}),
        lambda: RepairRequest.from_dict({"event_id": "e", "new_guests": [g_el.to_dict()], "solve_budget_sec": 0}),
        lambda: RepairResponse.from_dict({"event_id": "e", "best_flavor": "bad", "plans": {}, "elapsed_sec": 0}),
        lambda: RepairResponse.from_dict({"event_id": "e", "best_flavor": "comfort", "plans": [], "elapsed_sec": 0}),
        lambda: RepairResponse.from_dict({"event_id": "e", "best_flavor": "comfort", "plans": {}, "version": True, "elapsed_sec": 0}),
        lambda: ConflictItem.from_dict({"kind": "k", "message": "m", "required": -1, "available": 0, "deficit": 0}),
        lambda: Guest.from_dict({"id": "G1", "name": "A", "family_id": "F1", "age": 30, "feud_ids": [1]}),
        lambda: Guest.from_dict({"id": "G1", "name": "A", "family_id": "F1", "age": 30, "friend_group": 1}),
        lambda: Guest.from_dict({"id": "G1", "name": "A", "family_id": "F1", "age": 30, "elder_priority": True}),
        lambda: Guest.from_dict({"id": "G1", "name": "A", "family_id": "F1", "age": 30, "is_elder": "yes"}),
        lambda: Venue.from_dict({"width_m": 10, "height_m": 10, "aisle_x_min": 2, "aisle_x_max": 4, "fixtures": "bad"}),
    ):
        with pytest.raises(ValueError):
            bad_fn()
