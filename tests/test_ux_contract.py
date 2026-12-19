"""Phase 3 UX additive backend contract tests (POST /events, schema, vectors, SAM).

Covers:
  - schemas/event_io.schema.json (Draft 2020-12 referencing guest/table/venue)
  - POST /events default venue/tables, server-assigned unguessable event_id
  - moto DynamoDB POST /events -> GET /plan -> POST /solve -> POST /repair roundtrip
  - Validation rejections (dup IDs, >1000 guests, minor without guardian, self/unknown feud, >256 KB -> HTTP 400)
  - Strict CORS on POST /events (never '*')
  - local_api.py HTTP smoke for POST /events
  - tests/fixtures/rule_check_vectors.json size, coverage, and solver/cost.py parity
  - backend/template.yaml POST /events route + cfn-lint + sam validate --lint exit 0
"""

from __future__ import annotations

import http.client
import json
import math
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import boto3
import pytest
import yaml
from jsonschema import Draft202012Validator, ValidationError
from moto import mock_aws
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

_REPO_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _REPO_ROOT / "backend"
_SCHEMAS_DIR = _REPO_ROOT / "schemas"
_TEMPLATE_PATH = _BACKEND_DIR / "template.yaml"
_VECTORS_PATH = _REPO_ROOT / "tests" / "fixtures" / "rule_check_vectors.json"
_SAM_EXE = Path(r"C:\Program Files\Amazon\AWSSAMCLI\bin\sam.cmd")
_CFN_LINT_EXE = _REPO_ROOT / ".venv-dev" / "Scripts" / "cfn-lint.exe"

for _p in (str(_REPO_ROOT), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lambdas import api_handler, local_api
from lambdas.common import (
    EVENT_META_SK,
    InMemoryTable,
    MAX_GUESTS_PER_EVENT,
    MAX_HTTP_BODY_BYTES,
    query_prefix,
)
from solver.config import DEFAULT_CONFIG
from solver.cost import ProblemIndex, evaluate_full
from solver.models import FLAVORS, Guest, Table, Venue

TEST_TABLE_NAME = "shaadi-ux-contract-test"
TEST_REGION = "ap-south-1"
ALLOWED_ORIGIN = "http://localhost:4173"
DISALLOWED_ORIGIN = "https://untrusted.example"
EVENT_ID_RE = re.compile(r"^shaadi-[0-9a-f]{16}$")


def _build_registry() -> tuple[Registry, dict[str, dict[str, Any]]]:
    registry = Registry()
    schemas: dict[str, dict[str, Any]] = {}
    for filename in (
        "guest.schema.json",
        "table.schema.json",
        "venue.schema.json",
        "plan.schema.json",
        "repair_io.schema.json",
        "event_io.schema.json",
    ):
        doc = json.loads((_SCHEMAS_DIR / filename).read_text(encoding="utf-8"))
        schemas[filename] = doc
        registry = registry.with_resource(
            doc["$id"], Resource.from_contents(doc, default_specification=DRAFT202012)
        )
    return registry, schemas


SCHEMA_REGISTRY, SCHEMAS = _build_registry()


def _validator(schema_name: str, def_name: str | None = None) -> Draft202012Validator:
    doc = SCHEMAS[schema_name]
    if def_name is None:
        return Draft202012Validator(doc, registry=SCHEMA_REGISTRY)
    return Draft202012Validator(
        {"$ref": f"{doc['$id']}#/$defs/{def_name}"}, registry=SCHEMA_REGISTRY
    )


def _sample_guests() -> list[dict[str, Any]]:
    """Return a feasible 20-guest wedding with elders, WC, minor+guardian, and feud pair."""
    return [
        {"id": "G01", "name": "Nani Kamla", "family_id": "F1", "age": 74, "wheelchair": True, "side": "bride", "diet": "jain"},
        {"id": "G02", "name": "Rohan Mehta", "family_id": "F1", "age": 38, "side": "bride", "diet": "veg"},
        {"id": "G03", "name": "Anjali Mehta", "family_id": "F1", "age": 35, "side": "bride", "diet": "veg"},
        {"id": "G04", "name": "Ira Mehta", "family_id": "F1", "age": 9, "side": "bride", "diet": "veg"},
        {"id": "G05", "name": "Dada Mohan", "family_id": "F2", "age": 79, "side": "groom", "diet": "veg"},
        {"id": "G06", "name": "Vikram Iyer", "family_id": "F2", "age": 42, "wheelchair": True, "side": "groom", "diet": "veg"},
        {"id": "G07", "name": "Kavita Iyer", "family_id": "F2", "age": 40, "side": "groom", "diet": "veg"},
        {"id": "G08", "name": "Ramesh Chacha", "family_id": "F3", "age": 54, "side": "groom", "diet": "veg", "feud_ids": ["G09"]},
        {"id": "G09", "name": "Suresh Mama", "family_id": "F4", "age": 52, "side": "bride", "diet": "non_veg", "feud_ids": ["G08"]},
        {"id": "G10", "name": "Priya Verma", "family_id": "F5", "age": 30, "side": "bride", "diet": "veg"},
        {"id": "G11", "name": "Karan Kapoor", "family_id": "F5", "age": 32, "side": "bride", "diet": "non_veg"},
        {"id": "G12", "name": "Meera Sharma", "family_id": "F6", "age": 29, "side": "groom", "diet": "jain"},
        {"id": "G13", "name": "Arjun Khanna", "family_id": "F6", "age": 31, "side": "groom", "diet": "veg"},
        {"id": "G14", "name": "Sonia Nair", "family_id": "F7", "age": 28, "side": "both", "diet": "veg"},
        {"id": "G15", "name": "Dev Patel", "family_id": "F7", "age": 29, "side": "both", "diet": "veg"},
        {"id": "G16", "name": "Neha Rao", "family_id": "F8", "age": 36, "side": "bride", "diet": "veg"},
        {"id": "G17", "name": "Amit Rao", "family_id": "F8", "age": 39, "side": "bride", "diet": "veg"},
        {"id": "G18", "name": "Pooja Joshi", "family_id": "F9", "age": 33, "side": "groom", "diet": "jain"},
        {"id": "G19", "name": "Deepak Joshi", "family_id": "F9", "age": 35, "side": "groom", "diet": "veg"},
        {"id": "G20", "name": "Riya Singh", "family_id": "F10", "age": 27, "side": "both", "diet": "non_veg"},
    ]


def _invoke(
    ddb: Any,
    sfn: Any,
    method: str,
    path: str,
    body: dict[str, Any] | str | None = None,
    *,
    origin: str | None = ALLOWED_ORIGIN,
    request_id: str = "ux-req-01",
) -> tuple[int, dict[str, str], dict[str, Any]]:
    headers: dict[str, str] = {}
    if origin is not None:
        headers["Origin"] = origin
    raw_body = json.dumps(body) if isinstance(body, dict) else body
    event: dict[str, Any] = {
        "requestContext": {"http": {"method": method}, "requestId": request_id},
        "rawPath": path,
        "queryStringParameters": None,
        "pathParameters": None,
        "headers": headers,
        "body": raw_body,
        "isBase64Encoded": False,
    }
    resp = api_handler.handler(
        event,
        table=ddb,
        sfn_client=sfn,
        state_machine_arn=local_api.LOCAL_STATE_MACHINE_ARN,
    )
    return int(resp["statusCode"]), dict(resp["headers"]), json.loads(resp["body"])


def _create_moto_table() -> Any:
    ddb_res = boto3.resource("dynamodb", region_name=TEST_REGION)
    table = ddb_res.create_table(
        TableName=TEST_TABLE_NAME,
        BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[
            {"AttributeName": "PK", "AttributeType": "S"},
            {"AttributeName": "SK", "AttributeType": "S"},
        ],
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
        SSESpecification={"Enabled": True},
    )
    table.wait_until_exists()
    return table


class _CfnYamlLoader(yaml.SafeLoader):
    pass


def _cfn_tag_constructor(loader: yaml.Loader, tag_suffix: str, node: yaml.Node) -> Any:
    if isinstance(node, yaml.ScalarNode):
        return {f"Fn::{tag_suffix}": loader.construct_scalar(node)}
    if isinstance(node, yaml.SequenceNode):
        return {f"Fn::{tag_suffix}": loader.construct_sequence(node)}
    if isinstance(node, yaml.MappingNode):
        return {f"Fn::{tag_suffix}": loader.construct_mapping(node)}
    return None


_CfnYamlLoader.add_multi_constructor("!", _cfn_tag_constructor)


def test_event_io_schema_accepts_valid_and_rejects_invalid() -> None:
    req_validator = _validator("event_io.schema.json", "CreateEventRequest")
    resp_validator = _validator("event_io.schema.json", "CreateEventResponse")

    minimal_req = {"name": "Custom Shaadi", "guests": _sample_guests()[:2]}
    req_validator.validate(minimal_req)

    # Full request via handler produces valid response
    ddb = InMemoryTable()
    sfn = local_api.LocalStateMachine(ddb)
    status, headers, created = _invoke(ddb, sfn, "POST", "/events", minimal_req)
    assert status == 200
    assert headers.get("X-Request-Id") == "ux-req-01"
    resp_validator.validate(created)

    # Reject invalid CreateEventRequest payloads
    with pytest.raises(ValidationError):
        req_validator.validate({"guests": _sample_guests()[:1]})
    with pytest.raises(ValidationError):
        req_validator.validate({"name": "", "guests": []})
    with pytest.raises(ValidationError):
        req_validator.validate({"name": "Bad", "guests": _sample_guests()[:1], "extra": True})
    with pytest.raises(ValidationError):
        req_validator.validate(
            {
                "name": "TooMany",
                "guests": [
                    {"id": f"G{i}", "name": f"G{i}", "family_id": f"F{i}", "age": 30}
                    for i in range(MAX_GUESTS_PER_EVENT + 1)
                ],
            }
        )

    # Reject predictable event_id or non-custom scenario on CreateEventResponse
    bad_resp = dict(created, event_id="demo-baseline", share_path="/?event=demo-baseline")
    with pytest.raises(ValidationError):
        resp_validator.validate(bad_resp)
    with pytest.raises(ValidationError):
        resp_validator.validate(dict(created, scenario="baseline"))


def test_create_event_defaults_and_ignores_client_event_id() -> None:
    ddb = InMemoryTable()
    sfn = local_api.LocalStateMachine(ddb)
    guests = _sample_guests()

    st1, hdr1, ev1 = _invoke(
        ddb,
        sfn,
        "POST",
        "/events",
        {"event_id": "client-evil-id", "name": "Mehta Wedding", "guests": guests},
        origin=ALLOWED_ORIGIN,
        request_id="req-create-1",
    )
    assert st1 == 200
    assert hdr1.get("Access-Control-Allow-Origin") == ALLOWED_ORIGIN
    assert hdr1.get("X-Request-Id") == "req-create-1"
    assert EVENT_ID_RE.match(ev1["event_id"]), f"Bad event_id: {ev1['event_id']!r}"
    assert ev1["event_id"] != "client-evil-id"
    assert ev1["share_path"] == f"/?event={ev1['event_id']}"
    assert ev1["scenario"] == "custom"
    assert ev1["latest_version"] is None
    assert ev1["venue"]["width_m"] == 24.0
    assert ev1["venue"]["height_m"] == 18.0
    wc_count = sum(1 for g in ev1["guests"] if g["wheelchair"])
    assert sum(t["capacity"] for t in ev1["tables"]) >= len(ev1["guests"]) + wc_count
    assert sum(1 for t in ev1["tables"] if t["accessible"]) >= 2
    assert len(ev1["warmth_grid"]["values"]) == 18
    assert len(ev1["warmth_grid"]["values"][0]) == 24
    _validator("event_io.schema.json", "CreateEventResponse").validate(ev1)

    # Second call produces a different unguessable event_id
    st2, _, ev2 = _invoke(
        ddb,
        sfn,
        "POST",
        "/events",
        {"name": "Mehta Wedding", "guests": guests},
        request_id="req-create-2",
    )
    assert st2 == 200
    assert EVENT_ID_RE.match(ev2["event_id"])
    assert ev2["event_id"] != ev1["event_id"]

    # Custom venue only (auto-generates tables fitting custom hall)
    custom_venue = {
        "name": "Garden Lawn",
        "width_m": 30.0,
        "height_m": 20.0,
        "aisle_x_min": 13.0,
        "aisle_x_max": 17.0,
        "fixtures": [{"id": "H1", "type": "heater", "x": 11.0, "y": 10.0, "weight": 10.0, "enabled": True}],
    }
    st3, _, ev3 = _invoke(ddb, sfn, "POST", "/events", {"name": "Lawn Party", "venue": custom_venue, "guests": guests})
    assert st3 == 200
    assert ev3["venue"]["width_m"] == 30.0
    assert sum(t["capacity"] for t in ev3["tables"]) >= len(guests) + wc_count
    assert sum(1 for t in ev3["tables"] if t["accessible"]) >= 2
    _validator("event_io.schema.json", "CreateEventResponse").validate(ev3)

    # 400-guest default table sizing check (fits in < 256 KB body)
    big_guests = [
        {
            "id": f"G{i:03d}",
            "name": f"Guest {i}",
            "family_id": f"F{i // 4:03d}",
            "age": 32,
            "wheelchair": (i < 6),
        }
        for i in range(400)
    ]
    st4, _, ev4 = _invoke(ddb, sfn, "POST", "/events", {"name": "Grand 400", "guests": big_guests})
    assert st4 == 200
    assert sum(t["capacity"] for t in ev4["tables"]) >= 406
    assert sum(1 for t in ev4["tables"] if t["accessible"]) >= math.ceil(6 / 2)


@mock_aws
def test_moto_post_events_get_plan_solve_repair_roundtrip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SECURITY_TOKEN", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", TEST_REGION)
    monkeypatch.setenv("AWS_REGION", TEST_REGION)
    monkeypatch.setenv("TABLE_NAME", TEST_TABLE_NAME)

    ddb_table = _create_moto_table()
    sfn = local_api.LocalStateMachine(ddb_table, parallel=True)

    late_demo = [
        {"id": "L01", "name": "Late Uncle", "family_id": "FL1", "age": 48, "side": "bride", "diet": "veg", "is_late_rsvp": True},
        {"id": "L02", "name": "Late Aunt", "family_id": "FL1", "age": 45, "side": "bride", "diet": "veg", "is_late_rsvp": True},
    ]
    st, hdrs, created = _invoke(
        ddb_table,
        sfn,
        "POST",
        "/events",
        {
            "name": "Sharma Custom Reception",
            "guests": _sample_guests(),
            "late_rsvp_demo": late_demo,
        },
        request_id="moto-create-1",
    )
    assert st == 200
    assert hdrs.get("X-Request-Id") == "moto-create-1"
    _validator("event_io.schema.json", "CreateEventResponse").validate(created)
    event_id = created["event_id"]

    # Verify DynamoDB persistence
    meta_item = ddb_table.get_item(Key={"PK": event_id, "SK": EVENT_META_SK})["Item"]
    assert meta_item["scenario"] == "custom"
    assert meta_item["share_path"] == f"/?event={event_id}"
    assert len(query_prefix(ddb_table, event_id, "guest#")) == 20
    assert len(query_prefix(ddb_table, event_id, "table#")) == len(created["tables"])

    # GET /plan/{event_id} BEFORE solving
    st, _, pre = _invoke(ddb_table, sfn, "GET", f"/plan/{event_id}", request_id="moto-get-1")
    assert st == 200
    assert pre["event_id"] == event_id
    assert pre["scenario"] == "custom"
    assert pre["version"] is None
    assert pre["latest_version"] is None
    assert pre["plans"] == {}
    assert len(pre["guests"]) == 20

    # POST /solve
    st, _, solved = _invoke(
        ddb_table, sfn, "POST", "/solve", {"event_id": event_id, "seed": 101}, request_id="moto-solve-1"
    )
    assert st == 200
    assert solved["feasible"] is True
    assert solved["version"] == 1
    assert set(solved["plans"].keys()) == set(FLAVORS)
    for flavor in FLAVORS:
        assert solved["plans"][flavor]["hard_violations"] == 0
        assert len(solved["plans"][flavor]["assignment"]) == 20

    # GET /plan/{event_id} AFTER solving
    st, _, post_solve = _invoke(ddb_table, sfn, "GET", f"/plan/{event_id}", request_id="moto-get-2")
    assert st == 200
    assert post_solve["scenario"] == "custom"
    assert post_solve["version"] == 1
    assert post_solve["latest_version"] == 1
    assert post_solve["feasible"] is True
    assert set(post_solve["plans"].keys()) == set(FLAVORS)

    # POST /repair (freeze 3 guests + add late RSVP pair)
    st, _, repaired = _invoke(
        ddb_table,
        sfn,
        "POST",
        "/repair",
        {
            "event_id": event_id,
            "base_version": 1,
            "base_flavor": "comfort",
            "new_guests": late_demo,
            "frozen_ids": ["G01", "G05", "G08"],
            "seed": 101,
        },
        request_id="moto-repair-1",
    )
    assert st == 200
    assert repaired["feasible"] is True
    assert repaired["version"] == 2
    assert repaired["diff"]["frozen_moved_count"] == 0
    assert len(repaired["diff"]["added_guests"]) == 2

    # GET /plan/{event_id} AFTER repairing
    st, _, post_repair = _invoke(ddb_table, sfn, "GET", f"/plan/{event_id}", request_id="moto-get-3")
    assert st == 200
    assert post_repair["version"] == 2
    assert post_repair["latest_version"] == 2
    assert len(post_repair["guests"]) == 22
    meta_after = ddb_table.get_item(Key={"PK": event_id, "SK": EVENT_META_SK})["Item"]
    assert meta_after["share_path"] == f"/?event={event_id}"


def test_create_event_validation_rejections_and_cors() -> None:
    ddb = InMemoryTable()
    sfn = local_api.LocalStateMachine(ddb)

    # Duplicate guest IDs
    st, _, body = _invoke(
        ddb,
        sfn,
        "POST",
        "/events",
        {
            "name": "Dup Test",
            "guests": [
                {"id": "G1", "name": "A", "family_id": "F1", "age": 30},
                {"id": "G1", "name": "B", "family_id": "F1", "age": 32},
            ],
        },
        origin=DISALLOWED_ORIGIN,
    )
    assert st == 400
    assert body["code"] == "BAD_REQUEST"
    assert "Duplicate guest ID" in body["message"]

    # > 1000 guests (compact payload stays well under 256 KB so guest-count limit triggers!)
    too_many = [{"id": f"G{i}", "name": "X", "family_id": "F", "age": 30} for i in range(MAX_GUESTS_PER_EVENT + 1)]
    st, hdrs, body = _invoke(ddb, sfn, "POST", "/events", {"name": "Huge", "guests": too_many}, origin=DISALLOWED_ORIGIN)
    assert st == 400
    assert "Access-Control-Allow-Origin" not in hdrs
    assert body["code"] == "BAD_REQUEST"
    assert "1000" in body["message"]

    # Minor without guardian
    st, _, body = _invoke(
        ddb,
        sfn,
        "POST",
        "/events",
        {"name": "Minor Test", "guests": [{"id": "M1", "name": "Kid", "family_id": "FK", "age": 10}]},
    )
    assert st == 400
    assert body["code"] == "BAD_REQUEST"
    assert "minor" in body["message"].lower()
    assert "guardian" in body["message"].lower()

    # Self-feud
    st, _, body = _invoke(
        ddb,
        sfn,
        "POST",
        "/events",
        {"name": "Self Feud", "guests": [{"id": "G1", "name": "A", "family_id": "F1", "age": 30, "feud_ids": ["G1"]}]},
    )
    assert st == 400
    assert "self-feud" in body["message"].lower()

    # Unknown feud target
    st, _, body = _invoke(
        ddb,
        sfn,
        "POST",
        "/events",
        {"name": "Unknown Feud", "guests": [{"id": "G1", "name": "A", "family_id": "F1", "age": 30, "feud_ids": ["G99"]}]},
    )
    assert st == 400
    assert "unknown feud" in body["message"].lower()

    # Missing / blank name, non-list guests, empty tables list
    for bad_payload in (
        {"guests": []},
        {"name": "   ", "guests": []},
        {"name": "Bad Guests", "guests": "not-a-list"},
        {"name": "Empty Tables", "guests": [], "tables": []},
    ):
        st, _, body = _invoke(ddb, sfn, "POST", "/events", bad_payload)
        assert st == 400
        assert body["code"] == "BAD_REQUEST"

    # > 256 KB raw body -> HTTP 400 PAYLOAD_TOO_LARGE
    oversized = json.dumps({"name": "Oversized", "guests": [], "pad": "x" * MAX_HTTP_BODY_BYTES})
    assert len(oversized.encode("utf-8")) > MAX_HTTP_BODY_BYTES
    st, hdrs, body = _invoke(ddb, sfn, "POST", "/events", oversized, origin=ALLOWED_ORIGIN)
    assert st == 400
    assert hdrs.get("Access-Control-Allow-Origin") == ALLOWED_ORIGIN
    assert body["code"] == "PAYLOAD_TOO_LARGE"


def test_local_api_http_post_events_smoke() -> None:
    server = local_api.create_server("127.0.0.1", 0, seed_baseline=False)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        payload = json.dumps({"name": "Local HTTP Shaadi", "guests": _sample_guests()}).encode("utf-8")
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request(
            "POST",
            "/events",
            body=payload,
            headers={"Content-Type": "application/json", "Origin": ALLOWED_ORIGIN},
        )
        resp = conn.getresponse()
        created = json.loads(resp.read().decode("utf-8"))
        conn.close()
        assert resp.status == 200
        assert resp.getheader("Access-Control-Allow-Origin") == ALLOWED_ORIGIN
        _validator("event_io.schema.json", "CreateEventResponse").validate(created)

        conn2 = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn2.request("GET", f"/plan/{created['event_id']}", headers={"Origin": ALLOWED_ORIGIN})
        resp2 = conn2.getresponse()
        loaded = json.loads(resp2.read().decode("utf-8"))
        conn2.close()
        assert resp2.status == 200
        assert loaded["scenario"] == "custom"
        assert len(loaded["guests"]) == 20

        # Oversized POST /events rejected cleanly with 400
        over = json.dumps({"name": "TooBig", "guests": [], "pad": "y" * MAX_HTTP_BODY_BYTES}).encode("utf-8")
        conn3 = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn3.request(
            "POST",
            "/events",
            body=over,
            headers={"Content-Type": "application/json", "Origin": ALLOWED_ORIGIN},
        )
        resp3 = conn3.getresponse()
        err = json.loads(resp3.read().decode("utf-8"))
        conn3.close()
        assert resp3.status == 400
        assert err["code"] == "PAYLOAD_TOO_LARGE"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_rule_check_vectors_fixture_integrity() -> None:
    assert _VECTORS_PATH.exists(), f"Missing fixture: {_VECTORS_PATH}"
    size = _VECTORS_PATH.stat().st_size
    assert size < 150_000, f"Fixture too large: {size} bytes"

    fixture = json.loads(_VECTORS_PATH.read_text(encoding="utf-8"))
    assert fixture["seed"] == 20261219
    assert len(fixture["vectors"]) == 1000

    venue = Venue.from_dict(fixture["venue"])
    tables = [Table.from_dict(t) for t in fixture["tables"]]
    guests = [Guest.from_dict(g) for g in fixture["guests"]]
    frozen_ids = list(fixture["frozen_ids"])
    baseline = dict(fixture["baseline_assignment"])
    problem = ProblemIndex(guests, tables, venue, DEFAULT_CONFIG, frozen_ids=frozen_ids, baseline_assignment=baseline)
    weights = DEFAULT_CONFIG.effective_weights("comfort")

    cur = [problem.table_id_to_idx[baseline[g.id]] for g in guests]
    _, hv_cur, v_cur = evaluate_full(problem, cur, weights)
    assert hv_cur == 0 and v_cur == []

    seen_kinds: set[str] = set()
    for i, vec in enumerate(fixture["vectors"]):
        if vec.get("r"):
            cur = [problem.table_id_to_idx[baseline[g.id]] for g in guests]
            _, hv_cur, _ = evaluate_full(problem, cur, weights)
        g_idx = problem.guest_id_to_idx[vec["g"]]
        assert tables[cur[g_idx]].id == vec["f"], f"from_table mismatch at vector {i}"
        cur[g_idx] = problem.table_id_to_idx[vec["t"]]
        _, hv_after, v_after = evaluate_full(problem, cur, weights)
        assert hv_after - hv_cur == vec["d"], f"delta mismatch at vector {i}"
        norm_after = sorted(
            ([v.kind, v.table_id, sorted(v.guest_ids)] for v in v_after),
            key=lambda x: (x[0], x[1] or "", tuple(x[2])),
        )
        assert norm_after == vec["v"], f"violations mismatch at vector {i}"
        for k, _, _ in norm_after:
            seen_kinds.add(k)
        hv_cur = hv_after

    assert seen_kinds == {
        "capacity",
        "feud",
        "elder_draughty",
        "wheelchair_inaccessible",
        "wheelchair_over_limit",
        "minor_without_guardian",
        "frozen_moved",
    }


def test_template_post_events_route_and_lint() -> None:
    tpl = yaml.load(_TEMPLATE_PATH.read_text(encoding="utf-8"), Loader=_CfnYamlLoader)
    events = tpl["Resources"]["ApiFunction"]["Properties"]["Events"]
    assert "CreateEvent" in events
    create_ev = events["CreateEvent"]
    assert create_ev["Type"] == "HttpApi"
    assert create_ev["Properties"]["Path"] == "/events"
    assert create_ev["Properties"]["Method"] == "POST"
    assert create_ev["Properties"]["ApiId"] == {"Fn::Ref": "SeatingHttpApi"}

    # Strict CORS & throttling remain intact
    default_origins = str(tpl["Parameters"]["AllowedOrigins"]["Default"])
    assert "*" not in default_origins
    drs = tpl["Resources"]["SeatingHttpApi"]["Properties"]["DefaultRouteSettings"]
    assert drs["ThrottlingBurstLimit"] == 20
    assert drs["ThrottlingRateLimit"] == 10

    assert _CFN_LINT_EXE.exists(), f"cfn-lint not found at {_CFN_LINT_EXE}"
    cfn_proc = subprocess.run(
        [str(_CFN_LINT_EXE), str(_TEMPLATE_PATH)],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=str(_REPO_ROOT),
    )
    assert cfn_proc.returncode == 0, f"cfn-lint failed:\n{cfn_proc.stdout}\n{cfn_proc.stderr}"

    assert _SAM_EXE.exists(), f"sam CLI not found at {_SAM_EXE}"
    sam_proc = subprocess.run(
        [str(_SAM_EXE), "validate", "--lint", "--template-file", str(_TEMPLATE_PATH), "--region", TEST_REGION],
        capture_output=True,
        text=True,
        timeout=90,
        cwd=str(_REPO_ROOT),
    )
    assert sam_proc.returncode == 0, f"sam validate --lint failed:\n{sam_proc.stdout}\n{sam_proc.stderr}"
    assert "is a valid SAM Template" in (sam_proc.stdout + sam_proc.stderr)


def test_solve_preserves_locked_guests_with_frozen_ids_and_current_assignment() -> None:
    ddb = InMemoryTable()
    sfn = local_api.LocalStateMachine(ddb, parallel=True)

    st, _, seeded = _invoke(
        ddb, sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": "evt-lock-solve"}
    )
    assert st == 200

    # Initial solve to obtain a feasible base assignment
    st, _, initial = _invoke(
        ddb, sfn, "POST", "/solve", {"event_id": "evt-lock-solve", "seed": 101}
    )
    assert st == 200
    assert initial["feasible"] is True
    base_assignment = dict(initial["plans"]["comfort"]["assignment"])

    # Pick 5 guests to lock (2 elders + 1 wheelchair + 2 regular adults)
    locked: list[str] = []
    for g in seeded["guests"]:
        if g.get("is_elder") or g["age"] >= 70:
            locked.append(g["id"])
            if len(locked) == 2:
                break
    for g in seeded["guests"]:
        if g.get("wheelchair") and g["id"] not in locked:
            locked.append(g["id"])
            break
    for g in seeded["guests"]:
        if g["id"] not in locked and not g.get("is_elder") and not g.get("wheelchair"):
            locked.append(g["id"])
            if len(locked) == 5:
                break
    assert len(locked) == 5

    # Perturb a non-locked elder onto a draughty table so solver must actively re-optimize around locks
    draughty_tid = next(t["id"] for t in seeded["tables"] if t["zone"] == "draughty")
    perturbed_elder = next(
        g["id"] for g in seeded["guests"] if (g.get("is_elder") or g["age"] >= 70) and g["id"] not in locked
    )
    perturbed = dict(base_assignment)
    perturbed[perturbed_elder] = draughty_tid

    # Re-solve with frozen_ids + current_assignment
    st, _, resolved = _invoke(
        ddb,
        sfn,
        "POST",
        "/solve",
        {
            "event_id": "evt-lock-solve",
            "seed": 202,
            "frozen_ids": locked,
            "current_assignment": perturbed,
        },
        request_id="ux-lock-solve-1",
    )
    assert st == 200
    assert resolved["feasible"] is True
    assert set(resolved["plans"].keys()) == set(FLAVORS)
    for flavor in FLAVORS:
        plan = resolved["plans"][flavor]
        assert plan["hard_violations"] == 0
        for gid in locked:
            assert plan["assignment"][gid] == perturbed[gid], (
                f"Locked guest {gid} moved in flavor {flavor}: {perturbed[gid]} -> {plan['assignment'][gid]}"
            )
        assert plan["assignment"][perturbed_elder] != draughty_tid

    # Reject unknown guest ID in frozen_ids & unknown table ID in current_assignment with HTTP 400
    st, _, body = _invoke(
        ddb,
        sfn,
        "POST",
        "/solve",
        {"event_id": "evt-lock-solve", "frozen_ids": ["DOES_NOT_EXIST"], "current_assignment": base_assignment},
    )
    assert st == 400
    assert body["code"] == "BAD_REQUEST"
    assert "DOES_NOT_EXIST" in body["message"]

    bad_ca = dict(base_assignment)
    bad_ca[locked[0]] = "T999"
    st, _, body = _invoke(
        ddb,
        sfn,
        "POST",
        "/solve",
        {"event_id": "evt-lock-solve", "frozen_ids": locked, "current_assignment": bad_ca},
    )
    assert st == 400
    assert body["code"] == "BAD_REQUEST"
    assert "T999" in body["message"]
