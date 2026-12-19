"""Acceptance tests for solver/warmth.py and demo scenario warmth distributions."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from solver.config import DEFAULT_CONFIG
from solver.models import (
    Fixture,
    Table,
    Venue,
    validate_guest_dict,
    validate_table_dict,
    validate_venue_dict,
)
from solver.warmth import (
    classify_zone,
    compute_table_warmth,
    compute_warmth_grid,
    warmth_at_point,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load_scenario(filename: str) -> dict:
    return json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))


def test_warmth_formula_exact_heater_door_window() -> None:
    venue = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[
            Fixture(id="H1", type="heater", x=2.0, y=3.0, weight=12.0, enabled=True),
            Fixture(id="D1", type="door", x=5.0, y=7.0, weight=8.0, enabled=True),
            Fixture(id="W1", type="window", x=2.0, y=4.0, weight=4.0, enabled=True),
        ],
    )
    # Query at (2.0, 3.0):
    # H1: d^2 = 0 -> +12.0 / 1
    # D1: dx=3, dy=4, d^2 = 25 -> -8.0 / 26
    # W1: dx=0, dy=1, d^2 = 1 -> -4.0 / 2
    expected = (12.0 / 1.0) - (8.0 / 26.0) - (4.0 / 2.0)
    actual = warmth_at_point(2.0, 3.0, venue, DEFAULT_CONFIG)
    assert math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12)


def test_warmth_formula_uses_config_defaults_when_weight_none() -> None:
    venue = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[
            Fixture(id="H1", type="heater", x=0.0, y=0.0, weight=None, enabled=True),
            Fixture(id="D1", type="door", x=1.0, y=0.0, weight=None, enabled=True),
            Fixture(id="W1", type="window", x=0.0, y=2.0, weight=None, enabled=True),
        ],
    )
    cfg = DEFAULT_CONFIG
    expected = (
        cfg.warmth.heater_weight / (1.0 + 0.0)
        - cfg.warmth.door_weight / (1.0 + 1.0)
        - cfg.warmth.window_weight / (1.0 + 4.0)
    )
    assert math.isclose(warmth_at_point(0.0, 0.0, venue, cfg), expected, abs_tol=1e-12)


def test_disabled_heater_and_fixtures_ignored() -> None:
    venue = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[
            Fixture(id="H_OFF", type="heater", x=5.0, y=5.0, weight=20.0, enabled=False),
            Fixture(id="D_OFF", type="door", x=5.0, y=5.0, weight=10.0, enabled=False),
            Fixture(id="W_ON", type="window", x=5.0, y=6.0, weight=3.5, enabled=True),
        ],
    )
    expected = -3.5 / (1.0 + 1.0)
    assert math.isclose(warmth_at_point(5.0, 5.0, venue, DEFAULT_CONFIG), expected, abs_tol=1e-12)

    all_off = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[Fixture(id="H_OFF", type="heater", x=5.0, y=5.0, weight=20.0, enabled=False)],
    )
    assert warmth_at_point(5.0, 5.0, all_off, DEFAULT_CONFIG) == 0.0


def test_classify_zone_boundaries() -> None:
    cfg = DEFAULT_CONFIG
    wt = cfg.warmth.warm_threshold
    dt = cfg.warmth.draughty_threshold

    assert classify_zone(wt, cfg) == "warm"
    assert classify_zone(wt + 0.001, cfg) == "warm"
    assert classify_zone(wt - 1e-6, cfg) == "neutral"

    assert classify_zone(dt, cfg) == "draughty"
    assert classify_zone(dt - 0.001, cfg) == "draughty"
    assert classify_zone(dt + 1e-6, cfg) == "neutral"

    assert classify_zone(0.0, cfg) == "neutral"


def test_compute_table_warmth_returns_new_instances_and_grid_matches() -> None:
    venue = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[
            Fixture(id="H1", type="heater", x=4.0, y=4.0, weight=10.0, enabled=True),
            Fixture(id="D1", type="door", x=20.0, y=14.0, weight=6.0, enabled=True),
        ],
    )
    t_warm = Table(id="T1", x=4.0, y=4.0, capacity=10)
    t_cold = Table(id="T2", x=20.0, y=14.0, capacity=10)
    orig = [t_warm, t_cold]

    updated = compute_table_warmth(orig, venue, DEFAULT_CONFIG)
    assert len(updated) == 2
    assert updated[0] is not t_warm
    assert updated[1] is not t_cold
    # Originals must remain untouched
    assert t_warm.warmth == 0.0 and t_warm.zone == "neutral"
    assert updated[0].zone == "warm"
    assert updated[1].zone == "draughty"
    assert math.isclose(updated[0].warmth, warmth_at_point(4.0, 4.0, venue, DEFAULT_CONFIG), abs_tol=1e-12)
    assert math.isclose(updated[1].warmth, warmth_at_point(20.0, 14.0, venue, DEFAULT_CONFIG), abs_tol=1e-12)

    grid = compute_warmth_grid(venue, nx=6, ny=5, config=DEFAULT_CONFIG)
    assert len(grid["x_coords"]) == 6
    assert len(grid["y_coords"]) == 5
    assert len(grid["values"]) == 5
    assert all(len(row) == 6 for row in grid["values"])
    flat = [v for row in grid["values"] for v in row]
    assert math.isclose(grid["min_val"], min(flat), abs_tol=1e-9)
    assert math.isclose(grid["max_val"], max(flat), abs_tol=1e-9)
    # Spot check a grid cell against warmth_at_point
    sample_x = grid["x_coords"][2]
    sample_y = grid["y_coords"][3]
    assert grid["values"][3][2] == round(
        warmth_at_point(sample_x, sample_y, venue, DEFAULT_CONFIG), 4
    )


def test_demo_baseline_has_scarce_warm_and_sufficient_nondraughty() -> None:
    data = _load_scenario("demo_baseline.json")
    venue = validate_venue_dict(data["venue"])
    raw_tables = [validate_table_dict(t) for t in data["tables"]]
    guests = [validate_guest_dict(g) for g in data["guests"]]

    tables = compute_table_warmth(raw_tables, venue, DEFAULT_CONFIG)
    for orig, calc in zip(raw_tables, tables):
        assert orig.zone == calc.zone, f"Stored zone mismatch for {orig.id}: {orig.zone} != {calc.zone}"
        assert math.isclose(orig.warmth, calc.warmth, abs_tol=1e-3), (
            f"Stored warmth mismatch for {orig.id}: {orig.warmth} != {calc.warmth}"
        )

    elder_count = sum(1 for g in guests if g.is_elder)
    wc_count = sum(1 for g in guests if g.wheelchair)
    assert elder_count == 14
    assert wc_count == 6

    warm_seats = sum(t.capacity for t in tables if t.zone == "warm")
    neutral_seats = sum(t.capacity for t in tables if t.zone == "neutral")
    draughty_seats = sum(t.capacity for t in tables if t.zone == "draughty")
    non_draughty_seats = warm_seats + neutral_seats
    total_seats = sum(t.capacity for t in tables)

    assert warm_seats >= elder_count, f"Need >= {elder_count} warm seats, got {warm_seats}"
    # Warm seats should be scarce (not the whole room warm!)
    assert warm_seats < total_seats // 2, f"Warm zone not scarce: {warm_seats}/{total_seats}"
    assert non_draughty_seats >= elder_count, (
        f"Need >= {elder_count} non-draughty seats, got {non_draughty_seats}"
    )
    assert draughty_seats > 0, "Expected some draughty tables in baseline scenario"

    wc_slots = sum(
        min(
            DEFAULT_CONFIG.max_wheelchairs_per_table,
            t.capacity // (1 + DEFAULT_CONFIG.wheelchair_extra_seats),
        )
        for t in tables
        if t.accessible
    )
    assert wc_slots >= wc_count, f"Need >= {wc_count} accessible wheelchair slots, got {wc_slots}"


def test_demo_heater_off_is_strictly_infeasible_on_elder_draughty() -> None:
    baseline = _load_scenario("demo_baseline.json")
    off_data = _load_scenario("demo_heater_off.json")

    venue_off = validate_venue_dict(off_data["venue"])
    tables_off_raw = [validate_table_dict(t) for t in off_data["tables"]]
    guests_off = [validate_guest_dict(g) for g in off_data["guests"]]

    heaters = [f for f in venue_off.fixtures if f.type == "heater"]
    assert len(heaters) >= 2
    assert all(not h.enabled for h in heaters), "All heaters must be disabled in demo_heater_off.json"

    # Same guest IDs and table geometry as baseline
    assert [g["id"] for g in off_data["guests"]] == [g["id"] for g in baseline["guests"]]
    assert [
        (t["id"], t["x"], t["y"], t["capacity"], t["accessible"]) for t in off_data["tables"]
    ] == [
        (t["id"], t["x"], t["y"], t["capacity"], t["accessible"]) for t in baseline["tables"]
    ]

    tables_off = compute_table_warmth(tables_off_raw, venue_off, DEFAULT_CONFIG)
    for orig, calc in zip(tables_off_raw, tables_off):
        assert orig.zone == calc.zone, f"Stored zone mismatch for {orig.id}: {orig.zone} != {calc.zone}"

    elder_count = sum(1 for g in guests_off if g.is_elder)
    non_draughty_seats = sum(t.capacity for t in tables_off if t.zone != "draughty")
    warm_seats = sum(t.capacity for t in tables_off if t.zone == "warm")
    assert elder_count == 14
    assert warm_seats == 0
    assert non_draughty_seats < elder_count, (
        f"heater_off must have < {elder_count} non-draughty seats, got {non_draughty_seats}"
    )
