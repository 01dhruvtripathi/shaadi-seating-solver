"""Unit and integration tests for backend/lambdas handlers and local_api."""

from __future__ import annotations

import json
import sys
import threading
import time
import urllib.error
import urllib.request
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _REPO_ROOT / "backend"
for _p in (str(_REPO_ROOT), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lambdas import api_handler, local_api, pick_best, solve_worker, validate
from lambdas.common import (
    InMemoryTable,
    from_ddb,
    json_byte_size,
    log_json,
    plan_flavor_sk,
    to_ddb,
)
from solver.models import FLAVORS, ConflictReport, PlanResult

SFN_EXPRESS_LIMIT = 262_144  # 256 KB
DDB_ITEM_LIMIT = 409_600     # 400 KB
ALLOWED_ORIGIN = "http://localhost:4173"
DISALLOWED_ORIGIN = "https://evil.example"


def _make_event(
    method: str,
    path: str,
    body: dict[str, Any] | str | None = None,
    *,
    query: dict[str, str] | None = None,
    path_params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
    request_id: str = "test-req-01",
) -> dict[str, Any]:
    raw_body: str | None
    if isinstance(body, dict):
        raw_body = json.dumps(body)
    else:
        raw_body = body
    event: dict[str, Any] = {
        "requestContext": {
            "http": {"method": method},
            "requestId": request_id,
        },
        "rawPath": path,
        "queryStringParameters": query,
        "pathParameters": path_params,
        "headers": dict(headers) if headers is not None else {},
        "body": raw_body,
        "isBase64Encoded": False,
    }
    return event


def _invoke(
    table: InMemoryTable,
    sfn: local_api.LocalStateMachine,
    method: str,
    path: str,
    body: dict[str, Any] | str | None = None,
    *,
    query: dict[str, str] | None = None,
    path_params: dict[str, str] | None = None,
    origin: str | None = ALLOWED_ORIGIN,
    headers: dict[str, str] | None = None,
    request_id: str = "test-req-01",
) -> tuple[int, dict[str, str], dict[str, Any]]:
    req_headers = dict(headers) if headers is not None else {}
    if origin is not None and not any(k.lower() == "origin" for k in req_headers):
        req_headers["Origin"] = origin
    resp = api_handler.handler(
        _make_event(
            method,
            path,
            body,
            query=query,
            path_params=path_params,
            headers=req_headers,
            request_id=request_id,
        ),
        table=table,
        sfn_client=sfn,
        state_machine_arn=local_api.LOCAL_STATE_MACHINE_ARN,
    )
    return int(resp["statusCode"]), dict(resp["headers"]), json.loads(resp["body"])


def _assert_cors(
    headers: dict[str, str],
    *,
    expected_origin: str | None = ALLOWED_ORIGIN,
    expected_request_id: str | None = "test-req-01",
) -> None:
    acao = headers.get("Access-Control-Allow-Origin")
    assert acao != "*", "Access-Control-Allow-Origin must NEVER be wildcard '*'"
    if expected_origin is None:
        assert "Access-Control-Allow-Origin" not in headers
    else:
        assert acao == expected_origin
    assert headers.get("Vary") == "Origin"
    assert "GET" in headers["Access-Control-Allow-Methods"]
    assert "POST" in headers["Access-Control-Allow-Methods"]
    assert "OPTIONS" in headers["Access-Control-Allow-Methods"]
    assert "Content-Type" in headers["Access-Control-Allow-Headers"]
    assert "X-Request-Id" in headers["Access-Control-Allow-Headers"]
    if expected_request_id is not None:
        assert headers.get("X-Request-Id") == expected_request_id


def _assert_error_shape(
    headers: dict[str, str],
    body: dict[str, Any],
    *,
    expected_request_id: str = "test-req-01",
    expected_code: str | None = None,
) -> None:
    assert {"error", "code", "message", "request_id"}.issubset(body.keys())
    assert isinstance(body["error"], str) and body["error"]
    assert body["error"] == body["message"]
    assert body["request_id"] == expected_request_id
    assert headers.get("X-Request-Id") == expected_request_id
    if expected_code is not None:
        assert body["code"] == expected_code
    serialized = json.dumps(body)
    assert "Traceback" not in serialized
    assert 'File "' not in serialized


def _select_40_frozen_ids(guests: list[dict[str, Any]]) -> list[str]:
    """Select exactly 40 guests including elders and at least one minor-bearing family."""
    chosen: list[str] = []
    chosen_set: set[str] = set()

    def _add(gid: str) -> None:
        if gid not in chosen_set and len(chosen) < 40:
            chosen_set.add(gid)
            chosen.append(gid)

    # All elders first.
    for g in guests:
        if g.get("is_elder") or g["age"] >= 70:
            _add(g["id"])

    # Include a complete family with at least one minor.
    minor_fam = next(g["family_id"] for g in guests if g.get("is_minor") or g["age"] < 18)
    for g in guests:
        if g["family_id"] == minor_fam:
            _add(g["id"])

    # Pad deterministically to 40 guests.
    for g in guests:
        if len(chosen) >= 40:
            break
        _add(g["id"])

    assert len(chosen) == 40
    return chosen


def test_decimal_roundtrip_and_in_memory_table() -> None:
    sample = {
        "PK": "evt-1",
        "SK": "meta#1",
        "int_val": 42,
        "float_val": 3.14159,
        "zero_float": 0.0,
        "neg_float": -1.25,
        "flag_true": True,
        "flag_false": False,
        "none_val": None,
        "nested": {"scores": [1, 2.5, {"ok": True}]},
    }
    encoded = to_ddb(sample)
    assert isinstance(encoded["float_val"], Decimal)
    assert isinstance(encoded["neg_float"], Decimal)
    assert encoded["flag_true"] is True
    assert encoded["int_val"] == 42

    table = InMemoryTable()
    table.put_item(Item=sample)
    raw = table.get_item(Key={"PK": "evt-1", "SK": "meta#1"})["Item"]
    assert isinstance(raw["float_val"], Decimal)
    decoded = from_ddb(raw)
    assert decoded["int_val"] == 42
    assert decoded["float_val"] == pytest.approx(3.14159)
    assert decoded["neg_float"] == pytest.approx(-1.25)
    assert decoded["flag_true"] is True
    assert decoded["flag_false"] is False
    assert decoded["none_val"] is None
    assert decoded["nested"]["scores"][1] == pytest.approx(2.5)

    with pytest.raises(ValueError, match="Non-finite"):
        to_ddb({"bad": float("nan")})

    with table.batch_writer() as writer:
        writer.put_item(Item={"PK": "evt-1", "SK": "guest#G01", "age": 30})
        writer.put_item(Item={"PK": "evt-1", "SK": "guest#G02", "age": 72})
        writer.put_item(Item={"PK": "evt-1", "SK": "table#T01", "cap": 10})
    queried = table.query(
        KeyConditionExpression="PK = :pk AND begins_with(SK, :prefix)",
        ExpressionAttributeValues={":pk": "evt-1", ":prefix": "guest#"},
    )["Items"]
    assert [it["SK"] for it in queried] == ["guest#G01", "guest#G02"]

    with table.batch_writer() as writer:
        writer.delete_item(Key={"PK": "evt-1", "SK": "guest#G01"})
    assert table.get_item(Key={"PK": "evt-1", "SK": "guest#G01"}) == {}


def test_structured_json_logger_redacts_secrets() -> None:
    import io
    import logging

    logger = logging.getLogger("shaadi_lambdas")
    buf = io.StringIO()
    handler = logging.StreamHandler(buf)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    try:
        log_json(
            "INFO",
            "test log",
            request_id="req-9",
            event_id="evt-9",
            fn="unit_test",
            extra={"count": 3, "aws_secret_access_key": "SUPERSECRET", "auth_token": "tok"},
        )
    finally:
        logger.removeHandler(handler)

    lines = buf.getvalue().strip().splitlines()
    assert lines
    parsed = json.loads(lines[-1])
    assert parsed["level"] == "INFO"
    assert parsed["msg"] == "test log"
    assert parsed["request_id"] == "req-9"
    assert parsed["event_id"] == "evt-9"
    assert parsed["fn"] == "unit_test"
    assert parsed["extra"]["count"] == 3
    assert parsed["extra"]["aws_secret_access_key"] == "[REDACTED]"
    assert parsed["extra"]["auth_token"] == "[REDACTED]"


def test_options_cors_and_error_handling(monkeypatch: pytest.MonkeyPatch) -> None:
    table = InMemoryTable()
    sfn = local_api.LocalStateMachine(table, parallel=True)

    # OPTIONS preflight with allowed Origin -> echoes exact origin (never '*')
    status, headers, body = _invoke(table, sfn, "OPTIONS", "/solve", origin=ALLOWED_ORIGIN)
    assert status == 200
    _assert_cors(headers, expected_origin=ALLOWED_ORIGIN)
    assert body == {}

    # OPTIONS preflight with disallowed Origin -> omits Access-Control-Allow-Origin
    status, headers, body = _invoke(table, sfn, "OPTIONS", "/solve", origin=DISALLOWED_ORIGIN)
    assert status == 200
    _assert_cors(headers, expected_origin=None)
    assert body == {}

    # OPTIONS preflight with missing Origin -> omits Access-Control-Allow-Origin
    status, headers, body = _invoke(table, sfn, "OPTIONS", "/solve", origin=None)
    assert status == 200
    _assert_cors(headers, expected_origin=None)
    assert body == {}

    # OPTIONS preflight with wildcard Origin -> never echoes '*'
    status, headers, body = _invoke(table, sfn, "OPTIONS", "/solve", origin="*")
    assert status == 200
    _assert_cors(headers, expected_origin=None)
    assert body == {}

    # Even if ALLOWED_ORIGINS misconfigured with '*', wildcard is filtered out
    monkeypatch.setenv("ALLOWED_ORIGINS", "*, http://localhost:4173")
    status, headers, _ = _invoke(table, sfn, "OPTIONS", "/solve", origin="*")
    assert status == 200
    _assert_cors(headers, expected_origin=None)
    status, headers, _ = _invoke(table, sfn, "OPTIONS", "/solve", origin=ALLOWED_ORIGIN)
    assert status == 200
    _assert_cors(headers, expected_origin=ALLOWED_ORIGIN)
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)

    # Unknown route -> 404
    status, headers, body = _invoke(table, sfn, "GET", "/does-not-exist")
    assert status == 404
    _assert_cors(headers)
    _assert_error_shape(headers, body, expected_code="NOT_FOUND")

    # Malformed JSON -> 400
    status, headers, body = _invoke(table, sfn, "POST", "/solve", "{not-json")
    assert status == 400
    _assert_cors(headers)
    _assert_error_shape(headers, body, expected_code="BAD_REQUEST")

    # Invalid scenario -> 400
    status, headers, body = _invoke(table, sfn, "POST", "/events/seed-demo", {"scenario": "monsoon"})
    assert status == 400
    _assert_cors(headers)
    _assert_error_shape(headers, body, expected_code="BAD_REQUEST")

    # Empty event_id -> 400
    status, headers, body = _invoke(table, sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": "  "})
    assert status == 400
    _assert_cors(headers)
    _assert_error_shape(headers, body, expected_code="BAD_REQUEST")

    # Missing event -> 404 on solve and GET plan
    status, headers, body = _invoke(table, sfn, "POST", "/solve", {"event_id": "missing-evt"})
    assert status == 404
    _assert_cors(headers)
    _assert_error_shape(headers, body, expected_code="NOT_FOUND")

    status, headers, body = _invoke(table, sfn, "GET", "/plan/missing-evt")
    assert status == 404
    _assert_cors(headers)
    _assert_error_shape(headers, body, expected_code="NOT_FOUND")

    # Seed baseline and test bad version / repair validation errors
    status, headers, seeded = _invoke(table, sfn, "POST", "/events/seed-demo", "")
    assert status == 200
    _assert_cors(headers)
    assert seeded["scenario"] == "baseline"
    eid = seeded["event_id"]

    status, headers, body = _invoke(table, sfn, "GET", f"/plan/{eid}", query={"version": "abc"})
    assert status == 400
    _assert_error_shape(headers, body, expected_code="BAD_REQUEST")
    status, headers, body = _invoke(table, sfn, "GET", f"/plan/{eid}", query={"version": "0"})
    assert status == 400
    _assert_error_shape(headers, body, expected_code="BAD_REQUEST")
    status, headers, body = _invoke(table, sfn, "GET", f"/plan/{eid}", query={"version": "9"})
    assert status == 404
    _assert_error_shape(headers, body, expected_code="NOT_FOUND")

    # Repair before solve -> 400
    status, headers, body = _invoke(
        table,
        sfn,
        "POST",
        "/repair",
        {"event_id": eid, "new_guests": seeded["late_rsvp_demo"], "frozen_ids": []},
    )
    assert status == 400
    _assert_error_shape(headers, body, expected_code="BAD_REQUEST")

    # Empty new_guests -> 400
    status, headers, body = _invoke(
        table,
        sfn,
        "POST",
        "/repair",
        {"event_id": eid, "new_guests": [], "frozen_ids": []},
    )
    assert status == 400
    _assert_error_shape(headers, body, expected_code="BAD_REQUEST")

    # Invalid guest age -> 400
    bad_guest = dict(seeded["late_rsvp_demo"][0])
    bad_guest["age"] = -5
    status, headers, body = _invoke(
        table,
        sfn,
        "POST",
        "/repair",
        {"event_id": eid, "new_guests": [bad_guest], "frozen_ids": []},
    )
    assert status == 400
    _assert_error_shape(headers, body, expected_code="BAD_REQUEST")


def test_full_seed_solve_repair_get_plan_and_payload_sizes() -> None:
    table = InMemoryTable()
    sfn = local_api.LocalStateMachine(table, parallel=True)

    # 1. Seed baseline (default empty body)
    status, headers, seeded = _invoke(table, sfn, "POST", "/events/seed-demo", {})
    assert status == 200
    _assert_cors(headers)
    event_id = seeded["event_id"]
    assert seeded["scenario"] == "baseline"
    assert seeded["latest_version"] is None
    assert len(seeded["tables"]) == 42
    assert len(seeded["guests"]) == 400
    assert len(seeded["late_rsvp_demo"]) == 5
    grid = seeded["warmth_grid"]
    assert len(grid["y_coords"]) == 18
    assert len(grid["x_coords"]) == 24
    assert len(grid["values"]) == 18
    assert len(grid["values"][0]) == 24

    # GET before solve
    status, _, pre = _invoke(table, sfn, "GET", f"/plan/{event_id}")
    assert status == 200
    assert pre["version"] is None
    assert pre["latest_version"] is None
    assert pre["feasible"] is None
    assert pre["plans"] == {}

    # 2. Solve baseline across all 5 seeds (< 15s)
    t0 = time.perf_counter()
    status, headers, solved = _invoke(table, sfn, "POST", "/solve", {"event_id": event_id})
    wall = time.perf_counter() - t0
    assert status == 200
    _assert_cors(headers)
    assert wall < 15.0, f"Full 5-seed solve took {wall:.2f}s (expected < 15s)"
    assert solved["event_id"] == event_id
    assert solved["version"] == 1
    assert solved["mode"] == "solve"
    assert solved["feasible"] is True
    assert solved["diff"] is None
    assert solved["conflict"] is None
    assert solved["execution_arn"]
    assert set(solved["plans"].keys()) == set(FLAVORS)

    for flavor in FLAVORS:
        plan_obj = PlanResult.from_dict(solved["plans"][flavor])
        assert plan_obj.hard_violations == 0
        assert len(plan_obj.assignment) == 400
        assert len(plan_obj.reasons) == 400
        assert all(len(r) > 0 for r in plan_obj.reasons.values())
        ddb_item = table.get_item(Key={"PK": event_id, "SK": plan_flavor_sk(1, flavor)})["Item"]
        assert json_byte_size(from_ddb(ddb_item)) < DDB_ITEM_LIMIT

    # Assert EVERY Step Functions Express intermediate payload < 256 KB
    for stage, size in sfn.last_payload_bytes.items():
        assert size < SFN_EXPRESS_LIMIT, f"SFN solve stage {stage} = {size} B >= {SFN_EXPRESS_LIMIT}"

    # 3. Repair: freeze 40 guests + add late_rsvp_demo family of 5
    frozen_ids = _select_40_frozen_ids(seeded["guests"])
    late_guests = seeded["late_rsvp_demo"]

    # Duplicate/colliding ID rejected with 400
    status, _, _ = _invoke(
        table,
        sfn,
        "POST",
        "/repair",
        {"event_id": event_id, "new_guests": [seeded["guests"][0]], "frozen_ids": []},
    )
    assert status == 400

    status, headers, repaired = _invoke(
        table,
        sfn,
        "POST",
        "/repair",
        {
            "event_id": event_id,
            "base_version": 1,
            "base_flavor": "comfort",
            "new_guests": late_guests,
            "frozen_ids": frozen_ids,
        },
    )
    assert status == 200
    _assert_cors(headers)
    assert repaired["version"] == 2
    assert repaired["mode"] == "repair"
    assert repaired["feasible"] is True
    assert repaired["conflict"] is None
    assert repaired["execution_arn"]
    diff = repaired["diff"]
    assert diff is not None
    assert len(diff["added_guests"]) == 5
    assert diff["frozen_count"] == 40
    assert diff["frozen_moved_count"] == 0
    assert diff["moved_count"] <= 12

    for flavor in FLAVORS:
        p = PlanResult.from_dict(repaired["plans"][flavor])
        assert p.hard_violations == 0
        assert len(p.assignment) == 405
        assert len(p.reasons) == 405
        assert p.diff is not None
        assert p.diff.frozen_moved_count == 0
        ddb_item = table.get_item(Key={"PK": event_id, "SK": plan_flavor_sk(2, flavor)})["Item"]
        assert json_byte_size(from_ddb(ddb_item)) < DDB_ITEM_LIMIT

    for stage, size in sfn.last_payload_bytes.items():
        assert size < SFN_EXPRESS_LIMIT, f"SFN repair stage {stage} = {size} B >= {SFN_EXPRESS_LIMIT}"

    # 4. GET /plan/{eventId} returns latest (v2) with 405 guests, ?version=1 returns v1
    status, _, latest = _invoke(table, sfn, "GET", f"/plan/{event_id}")
    assert status == 200
    assert latest["version"] == 2
    assert latest["latest_version"] == 2
    assert latest["feasible"] is True
    assert len(latest["guests"]) == 405
    assert latest["diff"] is not None
    assert latest["diff"]["moved_count"] <= 12

    status, _, v1 = _invoke(table, sfn, "GET", f"/plan/{event_id}", query={"version": "1"})
    assert status == 200
    assert v1["version"] == 1
    assert v1["latest_version"] == 2
    assert v1["diff"] is None

    # Re-seeding same event_id clears stale plans and late-RSVP guests
    status, _, reset = _invoke(table, sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": event_id})
    assert status == 200
    assert reset["latest_version"] is None
    assert len(reset["guests"]) == 400
    status, _, after_reset = _invoke(table, sfn, "GET", f"/plan/{event_id}")
    assert status == 200
    assert after_reset["version"] is None
    assert len(after_reset["guests"]) == 400


def test_heater_off_conflict_and_persistence() -> None:
    table = InMemoryTable()
    sfn = local_api.LocalStateMachine(table, parallel=True)

    status, _, seeded = _invoke(
        table,
        sfn,
        "POST",
        "/events/seed-demo",
        {"scenario": "heater_off", "event_id": "evt-heater-off"},
    )
    assert status == 200
    assert seeded["scenario"] == "heater_off"

    # Use single explicit seed to keep test fast while still running full SFN pipeline
    status, headers, solved = _invoke(
        table,
        sfn,
        "POST",
        "/solve",
        {"event_id": "evt-heater-off", "seed": 101},
    )
    assert status == 200
    _assert_cors(headers)
    assert solved["feasible"] is False
    assert solved["version"] is None
    assert solved["plans"] == {}
    assert solved["diff"] is None
    report = ConflictReport.from_dict(solved["conflict"])
    assert report.feasible is False
    assert report.hard_violations > 0
    assert "14" in report.summary
    assert "0" in report.summary
    assert len(report.fixes) >= 2

    # GET /plan/{eventId} surfaces persisted conflict_latest
    status, _, loaded = _invoke(table, sfn, "GET", "/plan/evt-heater-off")
    assert status == 200
    assert loaded["version"] is None
    assert loaded["feasible"] is False
    assert loaded["conflict"] is not None
    assert len(loaded["conflict"]["fixes"]) >= 2

    for stage, size in sfn.last_payload_bytes.items():
        assert size < SFN_EXPRESS_LIMIT, f"SFN conflict stage {stage} = {size} B >= {SFN_EXPRESS_LIMIT}"


def test_direct_step_function_task_handlers() -> None:
    table = InMemoryTable()
    status, _, seeded = _invoke(
        table,
        local_api.LocalStateMachine(table),
        "POST",
        "/events/seed-demo",
        {"scenario": "baseline", "event_id": "evt-direct"},
    )
    assert status == 200

    # Budget is always capped at 9.0s even if caller asks for 60s
    validated = validate.handler(
        {"mode": "solve", "event_id": "evt-direct", "seed": 101, "solve_budget_sec": 60.0},
        table=table,
    )
    assert validated["solve_budget_sec"] == pytest.approx(9.0)
    assert validated["seeds"] == [101]
    assert validated["current_assignment"] is None
    assert validated["frozen_ids"] == []
    assert validated["move_penalty"] is None
    assert "meta" in validated

    worker_out = solve_worker.handler(
        {
            "mode": validated["mode"],
            "event_id": validated["event_id"],
            "seed": 101,
            "solve_budget_sec": 1.5,
            "venue": validated["venue"],
            "tables": validated["tables"],
            "guests": validated["guests"],
            "config": validated["config"],
            "current_assignment": None,
            "frozen_ids": [],
            "move_penalty": None,
        }
    )
    assert worker_out["seed"] == 101
    assert set(worker_out["results"].keys()) == set(FLAVORS)

    picked = pick_best.handler(
        {
            "event_id": validated["event_id"],
            "mode": validated["mode"],
            "seeds": validated["seeds"],
            "meta": validated["meta"],
            "seed_results": [worker_out],
        }
    )
    assert picked["feasible"] is True
    assert picked["hard_violations"] == 0
    assert picked["best_flavor"] in FLAVORS
    assert "meta" in picked
    assert json_byte_size(picked) < SFN_EXPRESS_LIMIT


def test_local_api_http_server_smoke() -> None:
    server = local_api.create_server("127.0.0.1", 0, seed_baseline=True)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        # OPTIONS preflight with allowed Origin -> echoes exact origin (never '*')
        req = urllib.request.Request(
            f"{base}/solve",
            method="OPTIONS",
            headers={"Origin": ALLOWED_ORIGIN},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            assert resp.headers.get("Access-Control-Allow-Origin") == ALLOWED_ORIGIN
            assert resp.headers.get("Vary") == "Origin"
            assert resp.headers.get("X-Request-Id")

        # OPTIONS preflight with disallowed Origin -> omits Access-Control-Allow-Origin
        bad_origin_req = urllib.request.Request(
            f"{base}/solve",
            method="OPTIONS",
            headers={"Origin": DISALLOWED_ORIGIN},
        )
        with urllib.request.urlopen(bad_origin_req, timeout=5) as resp:
            assert resp.status == 200
            assert resp.headers.get("Access-Control-Allow-Origin") is None

        # OPTIONS preflight with missing Origin -> omits Access-Control-Allow-Origin (never '*')
        no_origin_req = urllib.request.Request(f"{base}/solve", method="OPTIONS")
        with urllib.request.urlopen(no_origin_req, timeout=5) as resp:
            assert resp.status == 200
            assert resp.headers.get("Access-Control-Allow-Origin") is None

        # Pre-seeded GET /plan/demo-baseline with allowed Origin
        get_req = urllib.request.Request(
            f"{base}/plan/demo-baseline",
            headers={"Origin": ALLOWED_ORIGIN},
        )
        with urllib.request.urlopen(get_req, timeout=5) as resp:
            assert resp.status == 200
            assert resp.headers.get("Access-Control-Allow-Origin") == ALLOWED_ORIGIN
            data = json.loads(resp.read().decode("utf-8"))
            assert data["event_id"] == "demo-baseline"
            assert len(data["guests"]) == 400
            assert len(data["tables"]) == 42
            assert data["request_id"] == resp.headers.get("X-Request-Id")

        # POST /events/seed-demo heater_off
        post_req = urllib.request.Request(
            f"{base}/events/seed-demo",
            data=json.dumps({"scenario": "heater_off"}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": ALLOWED_ORIGIN},
            method="POST",
        )
        with urllib.request.urlopen(post_req, timeout=5) as resp:
            assert resp.status == 200
            assert resp.headers.get("Access-Control-Allow-Origin") == ALLOWED_ORIGIN
            data = json.loads(resp.read().decode("utf-8"))
            assert data["scenario"] == "heater_off"

        # 404 check with structured error body and no stack trace
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"{base}/plan/nope", timeout=5)
        assert exc_info.value.code == 404
        assert exc_info.value.headers.get("Access-Control-Allow-Origin") is None
        err_body = json.loads(exc_info.value.read().decode("utf-8"))
        assert err_body["code"] == "NOT_FOUND"
        assert err_body["request_id"]
        assert "Traceback" not in json.dumps(err_body)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
