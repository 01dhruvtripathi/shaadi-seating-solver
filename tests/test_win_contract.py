"""Phase 4 (W2 + W5) additive backend contract tests.

Covers:
  - schemas/telemetry.schema.json (HealthResponse, Timings, AwsMeta)
  - GET /health (zero DynamoDB access, strict CORS, local_api HTTP smoke)
  - EventBridge Scheduler warmer payload ({source: "eventbridge.warmer", ...})
  - Per-stage timings + aws_meta on POST /solve, POST /repair, GET /plan/{eventId},
    and heater_off conflict path (including real ASL payload size check < 256 KB)
  - backend/template.yaml W2+W5 invariants: throttling 20/10, SolveReservedConcurrency=5,
    GET /health route, conditional EventBridge Scheduler warmer + scoped IAM role,
    CloudWatch Dashboard & Alarms, Outputs, cfn-lint exit 0, sam validate --lint exit 0
"""

from __future__ import annotations

import http.client
import json
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator, ValidationError

_REPO_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _REPO_ROOT / "backend"
_SCHEMAS_DIR = _REPO_ROOT / "schemas"
_TEMPLATE_PATH = _BACKEND_DIR / "template.yaml"
_ASL_PATH = _BACKEND_DIR / "statemachine" / "seating_workflow.asl.json"
_SAM_EXE = Path(r"C:\Program Files\Amazon\AWSSAMCLI\bin\sam.cmd")
_CFN_LINT_EXE = _REPO_ROOT / ".venv-dev" / "Scripts" / "cfn-lint.exe"

for _p in (str(_REPO_ROOT), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lambdas import api_handler, explain_conflict, local_api, pick_best, save_plan, solve_worker, validate
from lambdas.common import InMemoryTable, json_byte_size

TEST_REGION = "ap-south-1"
ALLOWED_ORIGIN = "http://localhost:4173"
DISALLOWED_ORIGIN = "https://untrusted.example"
SFN_EXPRESS_LIMIT = 262_144

_TELEMETRY_SCHEMA = json.loads((_SCHEMAS_DIR / "telemetry.schema.json").read_text(encoding="utf-8"))


def _telemetry_validator(def_name: str) -> Draft202012Validator:
    return Draft202012Validator({"$defs": _TELEMETRY_SCHEMA["$defs"], "$ref": f"#/$defs/{def_name}"})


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


class _ForbiddenTable:
    """Raises if any DynamoDB operation is attempted."""

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"GET /health must not touch DynamoDB (called {name})")


def _invoke(
    ddb: Any,
    sfn: Any,
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    *,
    origin: str | None = ALLOWED_ORIGIN,
    request_id: str = "win-req-01",
) -> tuple[int, dict[str, str], dict[str, Any]]:
    headers: dict[str, str] = {}
    if origin is not None:
        headers["Origin"] = origin
    event: dict[str, Any] = {
        "requestContext": {"http": {"method": method}, "requestId": request_id},
        "rawPath": path,
        "queryStringParameters": None,
        "pathParameters": None,
        "headers": headers,
        "body": json.dumps(body) if body is not None else None,
        "isBase64Encoded": False,
    }
    resp = api_handler.handler(
        event,
        table=ddb,
        sfn_client=sfn,
        state_machine_arn=local_api.LOCAL_STATE_MACHINE_ARN,
    )
    return int(resp["statusCode"]), dict(resp["headers"]), json.loads(resp["body"])


def _assert_timings_and_aws_meta(payload: dict[str, Any], *, expect_path: str) -> None:
    timings = payload["timings"]
    aws_meta = payload["aws_meta"]

    _telemetry_validator("Timings").validate(timings)
    _telemetry_validator("AwsMeta").validate(aws_meta)

    for key in ("validate_ms", "solve_max_ms", "pick_best_ms", "save_ms", "explain_ms", "total_ms"):
        assert isinstance(timings[key], (int, float)) and not isinstance(timings[key], bool)
        assert timings[key] >= 0.0

    assert isinstance(timings["solve_ms_per_seed"], dict)
    assert len(timings["solve_ms_per_seed"]) >= 1
    assert timings["solve_max_ms"] == pytest.approx(max(timings["solve_ms_per_seed"].values()), abs=0.01)
    assert timings["total_ms"] >= timings["solve_max_ms"]

    if expect_path == "save":
        assert timings["explain_ms"] == 0.0
        assert timings["save_ms"] >= 0.0
    else:
        assert timings["save_ms"] == 0.0
        assert timings["explain_ms"] >= 0.0

    assert aws_meta["region"]
    assert aws_meta["solve_memory_mb"] == 1769
    assert aws_meta["api_memory_mb"] == 512
    assert aws_meta["execution_arn"]
    assert aws_meta["state_machine_arn_hint"]
    assert "000000000000" not in str(aws_meta["state_machine_arn_hint"])


def test_health_endpoint_and_eventbridge_warmer_zero_ddb(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_REGION", TEST_REGION)
    monkeypatch.delenv("TABLE_NAME", raising=False)

    # Normal GET /health without even passing a DynamoDB table (proves no boto3/DDB call).
    status, headers, body = _invoke(_ForbiddenTable(), None, "GET", "/health", origin=ALLOWED_ORIGIN, request_id="health-01")
    assert status == 200
    assert headers.get("Access-Control-Allow-Origin") == ALLOWED_ORIGIN
    assert headers.get("X-Request-Id") == "health-01"
    _telemetry_validator("HealthResponse").validate(body)
    assert body["status"] == "ok"
    assert body["region"] == TEST_REGION
    assert body["version"] == "v5-final"
    assert body["warmer"] is False
    assert body["request_id"] == "health-01"

    # Disallowed origin is never echoed as wildcard '*'.
    st_bad, hdr_bad, _ = _invoke(_ForbiddenTable(), None, "GET", "/health", origin=DISALLOWED_ORIGIN, request_id="health-02")
    assert st_bad == 200
    assert "Access-Control-Allow-Origin" not in hdr_bad

    # EventBridge Scheduler warmer event shape from template.yaml.
    warmer_event = {
        "source": "eventbridge.warmer",
        "rawPath": "/health",
        "requestContext": {"http": {"method": "GET", "path": "/health"}},
    }
    resp = api_handler.handler(warmer_event)
    assert int(resp["statusCode"]) == 200
    warmer_body = json.loads(resp["body"])
    _telemetry_validator("HealthResponse").validate(warmer_body)
    assert warmer_body["status"] == "ok"
    assert warmer_body["warmer"] is True
    assert warmer_body["version"] == "v5-final"

    # local_api HTTP GET /health smoke check.
    server = local_api.create_server("127.0.0.1", 0, seed_baseline=False)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/health", headers={"Origin": ALLOWED_ORIGIN})
        http_resp = conn.getresponse()
        http_body = json.loads(http_resp.read().decode("utf-8"))
        conn.close()
        assert http_resp.status == 200
        assert http_resp.getheader("Access-Control-Allow-Origin") == ALLOWED_ORIGIN
        _telemetry_validator("HealthResponse").validate(http_body)
        assert http_body["warmer"] is False
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_telemetry_schema_rejects_bad_payloads() -> None:
    with pytest.raises(ValidationError):
        _telemetry_validator("HealthResponse").validate({"status": "down", "region": "ap-south-1", "version": "v4-win", "warmer": False, "request_id": "x", "timestamp": "2026-12-19T00:00:00Z"})
    with pytest.raises(ValidationError):
        _telemetry_validator("Timings").validate({"validate_ms": -1, "solve_ms_per_seed": {}, "solve_max_ms": 0, "pick_best_ms": 0, "save_ms": 0, "explain_ms": 0, "total_ms": 0})
    with pytest.raises(ValidationError):
        _telemetry_validator("AwsMeta").validate({"region": "ap-south-1", "solve_memory_mb": 1769, "api_memory_mb": 512, "execution_arn": None, "state_machine_arn_hint": None, "extra": 1})


def test_timings_and_aws_meta_solve_repair_get_and_conflict() -> None:
    ddb = InMemoryTable()
    sfn = local_api.LocalStateMachine(ddb, parallel=True)

    # 1. Seed baseline & solve (5 seeds)
    st, _, seeded = _invoke(ddb, sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": "evt-win-base"})
    assert st == 200
    st, _, solved = _invoke(ddb, sfn, "POST", "/solve", {"event_id": "evt-win-base"}, request_id="win-solve-1")
    assert st == 200
    assert solved["feasible"] is True
    _assert_timings_and_aws_meta(solved, expect_path="save")
    assert len(solved["timings"]["solve_ms_per_seed"]) == 5

    # Payload sizes stay well below 256 KB Express SFN cap.
    for stage, size in sfn.last_payload_bytes.items():
        assert size < SFN_EXPRESS_LIMIT, f"SFN payload too large at {stage}: {size} bytes"

    # 2. GET /plan/{eventId} reads persisted timings & aws_meta from plan#<v>#meta
    st, _, fetched = _invoke(ddb, sfn, "GET", "/plan/evt-win-base", request_id="win-get-1")
    assert st == 200
    _assert_timings_and_aws_meta(fetched, expect_path="save")
    assert fetched["timings"]["solve_ms_per_seed"] == solved["timings"]["solve_ms_per_seed"]

    # 3. Repair with late RSVP demo
    late_guests = list(seeded["late_rsvp_demo"])
    frozen = [seeded["guests"][0]["id"], seeded["guests"][1]["id"]]
    st, _, repaired = _invoke(
        ddb,
        sfn,
        "POST",
        "/repair",
        {
            "event_id": "evt-win-base",
            "base_version": 1,
            "base_flavor": "comfort",
            "new_guests": late_guests,
            "frozen_ids": frozen,
            "seed": 101,
        },
        request_id="win-repair-1",
    )
    assert st == 200
    assert repaired["feasible"] is True
    _assert_timings_and_aws_meta(repaired, expect_path="save")
    assert list(repaired["timings"]["solve_ms_per_seed"].keys()) == ["101"]

    st, _, fetched_v2 = _invoke(ddb, sfn, "GET", "/plan/evt-win-base", request_id="win-get-2")
    assert st == 200
    assert fetched_v2["version"] == 2
    _assert_timings_and_aws_meta(fetched_v2, expect_path="save")

    # 4. heater_off conflict path (infeasible -> ExplainConflict)
    st, _, _ = _invoke(ddb, sfn, "POST", "/events/seed-demo", {"scenario": "heater_off", "event_id": "evt-win-cold"})
    assert st == 200
    st, _, cold = _invoke(ddb, sfn, "POST", "/solve", {"event_id": "evt-win-cold", "seed": 101}, request_id="win-cold-1")
    assert st == 200
    assert cold["feasible"] is False
    _assert_timings_and_aws_meta(cold, expect_path="explain")

    st, _, cold_get = _invoke(ddb, sfn, "GET", "/plan/evt-win-cold", request_id="win-cold-get-1")
    assert st == 200
    assert cold_get["feasible"] is False
    _assert_timings_and_aws_meta(cold_get, expect_path="explain")

    # Direct ASL parameter-wiring sanity: validate -> solve_worker -> pick_best -> save_plan / explain_conflict
    asl = json.loads(_ASL_PATH.read_text(encoding="utf-8"))
    pick_params = asl["States"]["PickBest"]["Parameters"]
    assert "meta.$" in pick_params and "seed_results.$" in pick_params
    assert asl["States"]["SavePlan"]["InputPath"] == "$.picked"
    assert asl["States"]["ExplainConflict"]["InputPath"] == "$.picked"

    val_out = validate.handler({"mode": "solve", "event_id": "evt-win-cold", "seed": 101, "execution_arn": "arn:aws:states:ap-south-1:000000000000:express:shaadi-local:t1"}, table=ddb)
    assert val_out["meta"]["validate_ms"] >= 0.0
    sw_out = solve_worker.handler({
        "mode": "solve",
        "event_id": "evt-win-cold",
        "seed": 101,
        "solve_budget_sec": 1.0,
        "venue": val_out["venue"],
        "tables": val_out["tables"],
        "guests": val_out["guests"],
        "config": val_out["config"],
    })
    assert sw_out["solve_ms"] >= 0.0
    pb_out = pick_best.handler({
        "event_id": val_out["event_id"],
        "mode": val_out["mode"],
        "seeds": val_out["seeds"],
        "meta": val_out["meta"],
        "seed_results": [sw_out],
    })
    assert pb_out["timings"]["solve_ms_per_seed"]["101"] == sw_out["solve_ms"]
    assert json_byte_size(pb_out) < SFN_EXPRESS_LIMIT
    exp_out = explain_conflict.handler(pb_out, table=ddb)
    assert exp_out["timings"]["explain_ms"] >= 0.0
    assert exp_out["aws_meta"]["solve_memory_mb"] == 1769


def test_template_w2_w5_resources_iam_and_lint() -> None:
    tpl = yaml.load(_TEMPLATE_PATH.read_text(encoding="utf-8"), Loader=_CfnYamlLoader)
    params = tpl["Parameters"]
    conditions = tpl["Conditions"]
    resources = tpl["Resources"]
    outputs = tpl["Outputs"]

    # Parameters & conditions
    assert params["SolveReservedConcurrency"]["Default"] == 5
    assert params["SolveReservedConcurrency"]["MinValue"] == 0
    assert "HasReservedConcurrency" in conditions
    assert params["EnableWarmer"]["Default"] == "true"
    assert params["EnableWarmer"]["AllowedValues"] == ["true", "false"]
    assert "ShouldEnableWarmer" in conditions

    # HTTP API throttling, CORS X-Request-Id & /health route
    cors_cfg = resources["SeatingHttpApi"]["Properties"]["CorsConfiguration"]
    assert "X-Request-Id" in cors_cfg["AllowHeaders"]
    assert "X-Request-Id" in cors_cfg["ExposeHeaders"]
    drs = resources["SeatingHttpApi"]["Properties"]["DefaultRouteSettings"]
    assert drs["ThrottlingBurstLimit"] == 20
    assert drs["ThrottlingRateLimit"] == 10
    health_ev = resources["ApiFunction"]["Properties"]["Events"]["Health"]
    assert health_ev["Type"] == "HttpApi"
    assert health_ev["Properties"]["Path"] == "/health"
    assert health_ev["Properties"]["Method"] == "GET"

    # Conditional EventBridge Scheduler warmer + scoped IAM role (zero wildcards)
    warmer = resources["ApiWarmerSchedule"]
    assert warmer["Type"] == "AWS::Scheduler::Schedule"
    assert warmer["Condition"] == "ShouldEnableWarmer"
    assert warmer["Properties"]["ScheduleExpression"] == "rate(5 minutes)"
    assert warmer["Properties"]["FlexibleTimeWindow"] == {"Mode": "OFF"}
    warmer_input = json.loads(warmer["Properties"]["Target"]["Input"])
    assert warmer_input["source"] == "eventbridge.warmer"
    assert warmer_input["rawPath"] == "/health"

    role = resources["WarmerSchedulerRole"]
    assert role["Type"] == "AWS::IAM::Role"
    assert role["Condition"] == "ShouldEnableWarmer"
    stmts = role["Properties"]["Policies"][0]["PolicyDocument"]["Statement"]
    assert len(stmts) == 1
    assert stmts[0]["Action"] == ["lambda:InvokeFunction"]
    assert stmts[0]["Resource"] == {"Fn::GetAtt": "ApiFunction.Arn"}

    # Dashboard & alarms
    dash = resources["ShaadiSeatingDashboard"]
    assert dash["Type"] == "AWS::CloudWatch::Dashboard"
    dash_body = dash["Properties"]["DashboardBody"]["Fn::Sub"]
    for token in ("${ApiFunction}", "${SolveWorkerFunction}", "${SeatingStateMachine}", "${SeatingHttpApi}"):
        assert token in dash_body

    for alarm_name in ("Api5xxAlarm", "SolveErrorsAlarm", "StateMachineFailedAlarm"):
        assert resources[alarm_name]["Type"] == "AWS::CloudWatch::Alarm"
    assert resources["Api5xxAlarm"]["Properties"]["Threshold"] == 3
    assert resources["SolveErrorsAlarm"]["Properties"]["Threshold"] == 2
    assert resources["StateMachineFailedAlarm"]["Properties"]["Threshold"] == 1

    # Preserved cost/security posture
    assert resources["SeatingTable"]["Properties"]["BillingMode"] == "PAY_PER_REQUEST"
    assert resources["SeatingTable"]["Properties"]["SSESpecification"]["SSEEnabled"] is True
    assert resources["StateMachineLogGroup"]["Properties"]["RetentionInDays"] == 7
    assert resources["SolveWorkerFunction"]["Properties"]["ReservedConcurrentExecutions"] == {
        "Fn::If": [
            "HasReservedConcurrency",
            {"Fn::Ref": "SolveReservedConcurrency"},
            {"Fn::Ref": "AWS::NoValue"},
        ]
    }

    # New outputs
    for out_key in ("HealthUrl", "DashboardName", "WarmerScheduleName"):
        assert out_key in outputs
    assert outputs["WarmerScheduleName"]["Condition"] == "ShouldEnableWarmer"

    # cfn-lint + sam validate --lint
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


def test_non_finite_json_constants_rejected_400() -> None:
    """Audit S2 regression: NaN/Infinity/-Infinity JSON constants must return 400, never 500."""
    from lambdas.common import InMemoryTable

    ddb = InMemoryTable()
    bad_bodies = [
        ("POST", "/events", '{"name":"T","venue":{"width_m":NaN,"height_m":18,"aisle_x_min":10,"aisle_x_max":14,"fixtures":[]},"guests":[{"id":"G1","name":"A","family_id":"F1","age":30}]}'),
        ("POST", "/events", '{"name":"T","venue":{"width_m":24,"height_m":18,"aisle_x_min":10,"aisle_x_max":14,"fixtures":[{"id":"H1","type":"heater","x":Infinity,"y":5}]},"guests":[{"id":"G1","name":"A","family_id":"F1","age":30}]}'),
        ("POST", "/repair", '{"event_id":"demo-baseline","new_guests":[{"id":"N1","name":"N","family_id":"FN","age":30}],"move_penalty":NaN}'),
        ("POST", "/repair", '{"event_id":"demo-baseline","new_guests":[{"id":"N1","name":"N","family_id":"FN","age":30}],"move_penalty":Infinity}'),
        ("POST", "/repair", '{"event_id":"demo-baseline","new_guests":[{"id":"N1","name":"N","family_id":"FN","age":30}],"move_penalty":-Infinity}'),
    ]
    for method, path, raw_body in bad_bodies:
        resp = api_handler.handler(
            {
                "version": "2.0",
                "rawPath": path,
                "headers": {"content-type": "application/json", "origin": "http://localhost:4173"},
                "requestContext": {"http": {"method": method, "path": path}},
                "body": raw_body,
            },
            table=ddb,
        )
        assert resp["statusCode"] == 400, f"Expected 400 for {path} {raw_body}, got {resp}"
        payload = json.loads(resp["body"])
        assert payload["code"] == "BAD_REQUEST"
        assert "Non-finite" in payload["message"]
        assert "Traceback" not in resp["body"]
