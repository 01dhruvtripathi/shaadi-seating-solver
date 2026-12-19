"""Acceptance tests for conflict explainer on demo_heater_off.json and edge cases."""

from __future__ import annotations

import json
from pathlib import Path

from solver.anneal import solve_all_flavors
from solver.config import DEFAULT_CONFIG, SolverConfig
from solver.conflict import explain_conflicts
from solver.explain import materialize_plan
from solver.models import (
    ACTION_TYPES,
    FLAVORS,
    ConflictReport,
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


def _load_scenario(filename: str) -> tuple[list[Guest], list[Table], Venue, SolverConfig]:
    data = json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))
    venue = validate_venue_dict(data["venue"])
    tables = compute_table_warmth(
        [validate_table_dict(t) for t in data["tables"]], venue, DEFAULT_CONFIG
    )
    guests = [validate_guest_dict(g) for g in data["guests"]]
    cfg = SolverConfig.from_dict(data.get("config", {})) if data.get("config") else DEFAULT_CONFIG
    return guests, tables, venue, cfg


def test_heater_off_is_infeasible_and_explains_with_exact_numbers_and_fixes() -> None:
    guests, tables, venue, cfg = _load_scenario("demo_heater_off.json")
    non_draughty_seats = sum(t.capacity for t in tables if t.zone != "draughty")
    elder_count = sum(1 for g in guests if g.is_elder)
    assert elder_count == 14
    assert non_draughty_seats < elder_count

    results = solve_all_flavors(guests, tables, venue, config=cfg, seed=101)
    assert set(results.keys()) == set(FLAVORS)
    for fl in FLAVORS:
        assert results[fl].hard_violations > 0, (
            f"Expected heater_off flavor {fl} to be infeasible, got 0 violations"
        )

    plan = materialize_plan(results["comfort"], guests, tables, venue, config=cfg)
    report = explain_conflicts(guests, tables, venue, violations=plan.violations, config=cfg)
    rt = ConflictReport.from_dict(report.to_dict())
    assert rt.to_dict() == report.to_dict()

    assert report.feasible is False
    assert report.hard_violations > 0
    assert str(elder_count) in report.summary, (
        f"Summary missing elder count {elder_count!r}: {report.summary!r}"
    )
    assert str(non_draughty_seats) in report.summary, (
        f"Summary missing available non-draughty count {non_draughty_seats!r}: {report.summary!r}"
    )

    assert len(report.conflicts) >= 1
    elder_conflicts = [
        c for c in report.conflicts if c.required == elder_count and c.available == non_draughty_seats
    ]
    assert elder_conflicts, (
        f"Expected conflict with required={elder_count}, available={non_draughty_seats}; got {report.conflicts}"
    )
    assert elder_conflicts[0].deficit == elder_count - non_draughty_seats

    assert len(report.fixes) >= 2, f"Expected >= 2 fixes, got {len(report.fixes)}"
    valid_table_ids = {t.id for t in tables}
    valid_fixture_ids = {f.id for f in venue.fixtures}

    concrete_param_hits = 0
    for fix in report.fixes:
        assert fix.action_type in ACTION_TYPES
        assert fix.title.strip()
        assert fix.description.strip()
        assert fix.impact.strip()
        assert isinstance(fix.params, dict) and len(fix.params) > 0
        if "table_id" in fix.params and fix.params["table_id"] in valid_table_ids:
            concrete_param_hits += 1
        elif "fixture_id" in fix.params and fix.params["fixture_id"] in valid_fixture_ids:
            concrete_param_hits += 1
        elif "fixture_ids" in fix.params and any(fid in valid_fixture_ids for fid in fix.params["fixture_ids"]):
            concrete_param_hits += 1
        elif fix.action_type in ("relax_rule", "add_table") and any(
            isinstance(v, (int, float)) and v > 0 for v in fix.params.values()
        ):
            concrete_param_hits += 1

    assert concrete_param_hits >= 2, (
        f"Expected >= 2 fixes with concrete table/fixture/numeric params, got {report.fixes}"
    )

    print(
        f"\n[test_conflict_explainer] hard_violations={report.hard_violations} "
        f"summary={report.summary!r} conflicts={len(report.conflicts)} fixes={len(report.fixes)}"
    )
    for fx in report.fixes:
        print(f"  fix: [{fx.action_type}] {fx.title} | impact={fx.impact} | params={fx.params}")


def test_baseline_conflict_report_is_feasible() -> None:
    guests, tables, venue, cfg = _load_scenario("demo_baseline.json")
    report = explain_conflicts(guests, tables, venue, violations=[], config=cfg)
    assert report.feasible is True
    assert report.hard_violations == 0
    assert report.conflicts == []


def test_wheelchair_shortage_detected() -> None:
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
            Table(id="T02", x=10.0, y=6.0, capacity=10, accessible=False, near_aisle=True),
        ],
        venue,
        DEFAULT_CONFIG,
    )
    guests = [
        Guest(id=f"W{i}", name=f"WC {i}", family_id=f"FW{i}", age=40, wheelchair=True)
        for i in range(4)
    ]
    report = explain_conflicts(guests, tables, venue, violations=[], config=DEFAULT_CONFIG)
    assert report.feasible is False
    wc_conflict = [c for c in report.conflicts if c.required == 4 and c.available == 2 and c.deficit == 2]
    assert wc_conflict, f"Expected wheelchair deficit conflict, got {report.conflicts}"
    assert len(report.fixes) >= 2
    assert any(f.action_type == "convert_accessible" and f.params.get("table_id") == "T02" for f in report.fixes)
