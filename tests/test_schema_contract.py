"""Sanity tests verifying solver/models.py matches frozen JSON schemas."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from solver.config import DEFAULT_CONFIG, SolverConfig
from solver.models import (
    ConflictFix,
    ConflictItem,
    ConflictReport,
    CostBreakdown,
    Fixture,
    Guest,
    GuestMove,
    PlanResult,
    RepairRequest,
    RepairResponse,
    RippleDiff,
    Table,
    Venue,
    Violation,
    validate_guest_dict,
    validate_plan_dict,
    validate_repair_request_dict,
    validate_repair_response_dict,
    validate_table_dict,
    validate_venue_dict,
)

SCHEMAS_DIR = Path(__file__).resolve().parent.parent / "schemas"


def _load_schema(filename: str) -> dict:
    return json.loads((SCHEMAS_DIR / filename).read_text(encoding="utf-8"))


def test_all_schema_files_valid_json() -> None:
    expected = {
        "guest.schema.json",
        "table.schema.json",
        "venue.schema.json",
        "plan.schema.json",
        "repair_io.schema.json",
    }
    present = {p.name for p in SCHEMAS_DIR.glob("*.schema.json")}
    assert expected.issubset(present)
    for name in expected:
        schema = _load_schema(name)
        assert "$schema" in schema
        assert schema["$schema"].endswith("2020-12/schema")


def test_default_config_budget_amendment_1() -> None:
    assert DEFAULT_CONFIG.solve_budget_sec <= 9.0
    assert DEFAULT_CONFIG.per_flavor_budget_sec <= 3.0
    assert DEFAULT_CONFIG.per_flavor_budget_sec * 3 <= DEFAULT_CONFIG.solve_budget_sec
    assert len(DEFAULT_CONFIG.seeds) == 5
    rt = SolverConfig.from_dict(DEFAULT_CONFIG.to_dict())
    assert rt.solve_budget_sec == DEFAULT_CONFIG.solve_budget_sec
    assert rt.per_flavor_budget_sec == DEFAULT_CONFIG.per_flavor_budget_sec


def test_guest_schema_roundtrip_and_auto_flags() -> None:
    schema = _load_schema("guest.schema.json")
    elder = Guest(id="G001", name="Nani Sharma", family_id="F01", age=78, wheelchair=True, side="bride", diet="jain")
    data = elder.to_dict()
    assert set(data.keys()) == set(schema["properties"].keys())
    assert elder.is_elder is True
    assert elder.elder_priority >= 78
    assert validate_guest_dict(data).to_dict() == data

    minor = Guest(id="G002", name="Aarav", family_id="F01", age=9, side="bride", diet="veg")
    assert minor.is_minor is True
    assert minor.can_be_guardian is False

    with pytest.raises(ValueError):
        validate_guest_dict({"id": "G003", "name": "Bad", "family_id": "F01", "age": 30, "side": "alien"})


def test_table_and_venue_schema_roundtrip() -> None:
    table_schema = _load_schema("table.schema.json")
    venue_schema = _load_schema("venue.schema.json")

    t = Table(id="T01", x=4.0, y=5.0, capacity=10, accessible=True, near_aisle=True, warmth=0.82, zone="warm")
    tdata = t.to_dict()
    assert set(tdata.keys()) == set(table_schema["properties"].keys())
    assert validate_table_dict(tdata).to_dict() == tdata

    v = Venue(
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[Fixture(id="H1", type="heater", x=6.0, y=3.0, label="Stage Heater")],
    )
    vdata = v.to_dict()
    assert set(vdata.keys()) == set(venue_schema["properties"].keys())
    assert set(vdata["fixtures"][0].keys()) == set(venue_schema["properties"]["fixtures"]["items"]["properties"].keys())
    assert validate_venue_dict(vdata).to_dict() == vdata

    with pytest.raises(ValueError):
        validate_venue_dict({"width_m": 24, "height_m": 18, "aisle_x_min": 14, "aisle_x_max": 10, "fixtures": []})


def test_plan_and_repair_io_schema_roundtrip() -> None:
    plan_schema = _load_schema("plan.schema.json")
    repair_schema = _load_schema("repair_io.schema.json")

    diff = RippleDiff(
        added_guests=["G401"],
        moved_guests=[GuestMove(guest_id="G010", name="Rohan", from_table="T01", to_table="T02", is_new=False, reason="Made room for late RSVP family")],
        moved_count=1,
        frozen_moved_count=0,
        frozen_count=10,
    )
    plan = PlanResult(
        flavor="comfort",
        flavor_label="Comfort-first",
        seed=101,
        assignment={"G001": "T01", "G401": "T01"},
        reasons={"G001": ["Warm table near heater"], "G401": ["Seated with family"]},
        violations=[Violation(kind="feud", table_id="T01", guest_ids=["G001", "G401"], message="test")],
        hard_violations=0,
        cost=CostBreakdown(hard_cost=0.0, soft_cost=12.5, total_cost=12.5),
        elapsed_sec=2.1,
        iterations=12000,
        diff=diff,
    )
    pdata = plan.to_dict()
    assert set(pdata.keys()) == set(plan_schema["properties"].keys())
    assert validate_plan_dict(pdata).to_dict() == pdata

    req = RepairRequest(
        event_id="demo-event",
        new_guests=[Guest(id="G401", name="Late Guest", family_id="F_LATE", age=34)],
        frozen_ids=["G001"],
        base_version=1,
        base_flavor="comfort",
        current_assignment={"G001": "T01"},
        move_penalty=180.0,
    )
    req_data = req.to_dict()
    assert set(req_data.keys()) == set(repair_schema["$defs"]["RepairRequest"]["properties"].keys())
    assert validate_repair_request_dict(req_data).to_dict() == req_data

    conflict = ConflictReport(
        feasible=False,
        hard_violations=4,
        summary="14 elders need warm/non-draughty seats, only 10 available.",
        conflicts=[ConflictItem(kind="elder_warmth", message="Short 4 elder seats", required=14, available=10, deficit=4)],
        fixes=[
            ConflictFix(id="fix-1", title="Add heater near T12", description="Place a portable heater", impact="+10 warm seats", action_type="add_heater", params={"table_id": "T12"}),
            ConflictFix(id="fix-2", title="Convert T09 to accessible", description="Add aisle clearance", impact="+2 wheelchair spots", action_type="convert_accessible", params={"table_id": "T09"}),
        ],
    )
    resp = RepairResponse(
        event_id="demo-event",
        version=2,
        feasible=False,
        plans={"comfort": plan},
        best_flavor="comfort",
        diff=diff,
        conflict=conflict,
        elapsed_sec=8.4,
    )
    resp_data = resp.to_dict()
    assert set(resp_data.keys()) == set(repair_schema["$defs"]["RepairResponse"]["properties"].keys())
    assert validate_repair_response_dict(resp_data).to_dict() == resp_data
