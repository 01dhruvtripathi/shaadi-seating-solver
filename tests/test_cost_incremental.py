"""Fuzz and boundary tests for solver/cost.py incremental evaluator vs evaluate_full oracle."""

from __future__ import annotations

import json
import math
import random
from collections import defaultdict
from pathlib import Path

from solver.config import DEFAULT_CONFIG
from solver.cost import ProblemIndex, SeatingState, evaluate_full
from solver.models import (
    CostBreakdown,
    Fixture,
    Guest,
    Table,
    Venue,
    validate_guest_dict,
    validate_table_dict,
    validate_venue_dict,
)
from solver.warmth import compute_table_warmth

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _assert_breakdown_close(a: CostBreakdown, b: CostBreakdown, tol: float = 1e-5, ctx: str = "") -> None:
    fields = (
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
    for name in fields:
        va = getattr(a, name)
        vb = getattr(b, name)
        assert math.isclose(va, vb, rel_tol=0.0, abs_tol=tol), (
            f"CostBreakdown.{name} mismatch {ctx}: incremental={va!r}, oracle={vb!r}, diff={abs(va - vb)!r}"
        )


def _load_baseline_problem(frozen_count: int = 40) -> tuple[ProblemIndex, list[int], int]:
    data = json.loads((DATA_DIR / "demo_baseline.json").read_text(encoding="utf-8"))
    venue = validate_venue_dict(data["venue"])
    tables = compute_table_warmth(
        [validate_table_dict(t) for t in data["tables"]], venue, DEFAULT_CONFIG
    )
    guests = [validate_guest_dict(g) for g in data["guests"]]

    rng = random.Random(2026)
    init_assign = [rng.randrange(len(tables)) for _ in range(len(guests))]
    baseline_map = {g.id: tables[idx].id for g, idx in zip(guests, init_assign)}

    # Freeze 40 guests spread across multiple families (including middle/end members)
    frozen_ids = [guests[i * 9].id for i in range(frozen_count)]
    problem = ProblemIndex(
        guests=guests,
        tables=tables,
        venue=venue,
        config=DEFAULT_CONFIG,
        frozen_ids=frozen_ids,
        baseline_assignment=baseline_map,
    )
    return problem, init_assign, len(frozen_ids)


def test_incremental_fuzz_5000_plus_moves_matches_oracle() -> None:
    problem, init_assign, frozen_count = _load_baseline_problem(frozen_count=40)
    assert frozen_count == 40
    weights = DEFAULT_CONFIG.effective_weights("comfort")
    state = SeatingState(problem, init_assign, weights)

    # Check initial state matches oracle
    oracle_cb, oracle_hv, _ = evaluate_full(problem, state.assignment, weights)
    _assert_breakdown_close(state.cost_breakdown(), oracle_cb, ctx="initial")
    assert state.hard_violations_count() == oracle_hv

    rng = random.Random(999)
    n_g = problem.n_guests
    n_t = problem.n_tables
    n_f = len(problem.family_members)

    steps = 5500
    max_cost_err = 0.0
    max_delta_err = 0.0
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
            assert state.assignment == prev_assign, f"delta_move_guest mutated assignment at step {step}"
            actual_delta = state.apply_move_guest(g, t_new)
            move_kind = f"single(g={g},t={t_new})"
        elif r < 0.80:
            counts["swap"] += 1
            g1 = rng.randrange(n_g)
            g2 = rng.randrange(n_g)
            pred_delta = state.delta_swap_guests(g1, g2)
            assert state.assignment == prev_assign, f"delta_swap_guests mutated assignment at step {step}"
            actual_delta = state.apply_swap_guests(g1, g2)
            move_kind = f"swap(g1={g1},g2={g2})"
        else:
            counts["family"] += 1
            fam_idx = rng.randrange(n_f)
            t_new = rng.randrange(n_t)
            is_blocked = problem.family_has_frozen[fam_idx]
            pred_delta = state.delta_move_family(fam_idx, t_new)
            assert state.assignment == prev_assign, f"delta_move_family mutated assignment at step {step}"
            actual_delta = state.apply_move_family(fam_idx, t_new)
            if is_blocked:
                counts["family_blocked"] += 1
                assert pred_delta == 0.0
                assert actual_delta == 0.0
                assert state.assignment == prev_assign, (
                    f"Blocked frozen family {fam_idx} moved at step {step}"
                )
            move_kind = f"family(f={fam_idx},t={t_new})"

        diff_from_prev = state.total_cost - prev_total
        d_err1 = abs(pred_delta - actual_delta)
        d_err2 = abs(pred_delta - diff_from_prev)
        max_delta_err = max(max_delta_err, d_err1, d_err2)
        assert d_err1 <= 1e-5, (
            f"Step {step} {move_kind}: pred_delta={pred_delta} != actual_delta={actual_delta}"
        )
        assert d_err2 <= 1e-5, (
            f"Step {step} {move_kind}: pred_delta={pred_delta} != total_diff={diff_from_prev}"
        )

        # Verify against full independent oracle after EVERY single step
        inc_cb = state.cost_breakdown()
        inc_hv = state.hard_violations_count()
        oracle_cb, oracle_hv, _ = evaluate_full(problem, state.assignment, weights)
        max_cost_err = max(max_cost_err, abs(inc_cb.total_cost - oracle_cb.total_cost))
        _assert_breakdown_close(inc_cb, oracle_cb, tol=1e-5, ctx=f"step={step} {move_kind}")
        assert inc_hv == oracle_hv, (
            f"Step {step} {move_kind}: hard_violations_count inc={inc_hv} != oracle={oracle_hv}"
        )

    assert counts["family_blocked"] > 0, "Fuzz test should have hit at least one frozen-blocked family"
    assert len(state.collect_violations()) == len(evaluate_full(problem, state.assignment, weights)[2])
    print(
        f"\n[test_cost_incremental] steps={steps} counts={counts} "
        f"max_cost_err={max_cost_err:.3e} max_delta_err={max_delta_err:.3e}"
    )


def test_wheelchair_capacity_and_limit_boundaries() -> None:
    venue = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[Fixture(id="H1", type="heater", x=6.0, y=6.0, weight=15.0, enabled=True)],
    )
    tables = compute_table_warmth(
        [
            Table(id="T01", x=6.0, y=6.0, capacity=10, accessible=True, near_aisle=True),
            Table(id="T02", x=12.0, y=6.0, capacity=10, accessible=True, near_aisle=True),
            Table(id="T03", x=18.0, y=6.0, capacity=10, accessible=False, near_aisle=False),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    # 3 wheelchair guests + 7 regular guests (all adults, no feuds, single-person families)
    guests = [
        Guest(id=f"WC{i}", name=f"WC {i}", family_id=f"FW{i}", age=40, wheelchair=True)
        for i in range(3)
    ] + [
        Guest(id=f"A{i}", name=f"Adult {i}", family_id=f"FA{i}", age=35)
        for i in range(7)
    ]
    problem = ProblemIndex(guests, tables, venue=venue, config=DEFAULT_CONFIG)
    weights = DEFAULT_CONFIG.effective_weights("comfort")

    # Case 1: 2 WC + 6 others at T01 = 2*2 + 6 = 10/10 -> OK! Rest parked at T02 (1 WC + 1 other = 3/10)
    assign_ok = [0, 0, 1, 0, 0, 0, 0, 0, 0, 1]
    st = SeatingState(problem, assign_ok, weights)
    assert st.wc_count[0] == 2
    assert st.guest_count[0] == 8
    assert st.seat_load[0] == 10
    assert st.hard_violations_count() == 0
    assert st.cost_breakdown().hard_cost == 0.0
    oracle_cb, oracle_hv, oracle_v = evaluate_full(problem, assign_ok, weights)
    assert oracle_hv == 0 and oracle_v == []
    _assert_breakdown_close(st.cost_breakdown(), oracle_cb)

    # Case 2: Move 9th guest (A6, idx=9) onto T01 -> 2 WC + 7 others = load 11/10 -> capacity violation ONLY
    d_cap = st.delta_move_guest(9, 0)
    actual_cap = st.apply_move_guest(9, 0)
    assert math.isclose(d_cap, actual_cap, abs_tol=1e-5)
    assert st.seat_load[0] == 11
    assert st.hard_violations_count() == 1
    assert math.isclose(st.cost_breakdown().hard_cost, DEFAULT_CONFIG.hard.capacity, abs_tol=1e-5)
    v_cap = st.collect_violations()
    assert [v.kind for v in v_cap] == ["capacity"]

    # Move A6 back to T02, then swap A5 (idx=8) with WC2 (idx=2) -> T01 has 3 WC + 5 others = load 11/10
    # AND 3 WC > max 2 -> BOTH capacity AND wheelchair_over_limit!
    st.apply_move_guest(9, 1)
    assert st.hard_violations_count() == 0
    d_wc = st.delta_swap_guests(8, 2)
    actual_wc = st.apply_swap_guests(8, 2)
    assert math.isclose(d_wc, actual_wc, abs_tol=1e-5)
    assert st.wc_count[0] == 3
    assert st.seat_load[0] == 11
    assert st.hard_violations_count() == 2  # 1 cap excess + 1 wc over limit
    expected_hc = DEFAULT_CONFIG.hard.capacity + DEFAULT_CONFIG.hard.wheelchair_over_limit
    assert math.isclose(st.cost_breakdown().hard_cost, expected_hc, abs_tol=1e-5)
    assert {v.kind for v in st.collect_violations()} == {"capacity", "wheelchair_over_limit"}

    # Now move A4 (idx=7) to T02 -> T01 has 3 WC + 4 others = 10/10 load, ONLY wheelchair_over_limit!
    st.apply_move_guest(7, 1)
    assert st.seat_load[0] == 10
    assert st.wc_count[0] == 3
    assert st.hard_violations_count() == 1
    assert math.isclose(st.cost_breakdown().hard_cost, DEFAULT_CONFIG.hard.wheelchair_over_limit, abs_tol=1e-5)
    assert [v.kind for v in st.collect_violations()] == ["wheelchair_over_limit"]
    oracle_cb, oracle_hv, _ = evaluate_full(problem, st.assignment, weights)
    assert oracle_hv == 1
    _assert_breakdown_close(st.cost_breakdown(), oracle_cb)

    # Moving a wheelchair guest to inaccessible table T03 triggers wheelchair_inaccessible
    st.apply_move_guest(0, 2)
    assert any(v.kind == "wheelchair_inaccessible" and v.table_id == "T03" for v in st.collect_violations())


def test_atomic_family_move_blocked_if_any_member_frozen() -> None:
    venue = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[Fixture(id="H1", type="heater", x=6.0, y=6.0, weight=15.0, enabled=True)],
    )
    tables = compute_table_warmth(
        [
            Table(id="T01", x=6.0, y=6.0, capacity=10, accessible=True, near_aisle=True),
            Table(id="T02", x=9.0, y=6.0, capacity=10, accessible=True, near_aisle=True),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    guests = [
        Guest(id="G1", name="Parent 1", family_id="F1", age=40),
        Guest(id="G2", name="Parent 2", family_id="F1", age=38),
        Guest(id="G3", name="Child", family_id="F1", age=10),  # freeze LAST member!
        Guest(id="G4", name="Free 1", family_id="F2", age=32),
        Guest(id="G5", name="Free 2", family_id="F2", age=30),
    ]
    baseline = {g.id: "T01" for g in guests}
    problem = ProblemIndex(
        guests, tables, venue=venue, config=DEFAULT_CONFIG, frozen_ids=["G3"], baseline_assignment=baseline
    )
    weights = DEFAULT_CONFIG.effective_weights("family")
    state = SeatingState(problem, [0, 0, 0, 0, 0], weights)

    f1_idx = problem.family_ids.index("F1")
    f2_idx = problem.family_ids.index("F2")

    # F1 has G3 frozen -> blocked!
    assert problem.family_has_frozen[f1_idx] is True
    assert state.delta_move_family(f1_idx, 1) == 0.0
    assert state.apply_move_family(f1_idx, 1) == 0.0
    assert state.assignment == [0, 0, 0, 0, 0]
    assert state.frozen_moved_count == 0

    # F2 has no frozen members -> allowed!
    assert problem.family_has_frozen[f2_idx] is False
    pred = state.delta_move_family(f2_idx, 1)
    actual = state.apply_move_family(f2_idx, 1)
    assert math.isclose(pred, actual, abs_tol=1e-5)
    assert state.assignment == [0, 0, 0, 1, 1]
    assert state.moved_count == 2
    assert state.frozen_moved_count == 0

    # Direct single move of frozen guest G3 incurs frozen_moved penalty & violation
    d_frz = state.delta_move_guest(2, 1)
    act_frz = state.apply_move_guest(2, 1)
    assert math.isclose(d_frz, act_frz, abs_tol=1e-5)
    assert state.frozen_moved_count == 1
    assert state.cost_breakdown().hard_cost >= DEFAULT_CONFIG.hard.frozen_moved
    assert any(v.kind == "frozen_moved" and "G3" in v.guest_ids for v in state.collect_violations())
