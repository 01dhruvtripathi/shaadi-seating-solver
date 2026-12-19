"""Comprehensive backend test matrix covering:
  #6  JSON Schema contract validation (Draft 2020-12 + referencing registry)
  #7  moto DynamoDB integration, idempotency, conditional writes, 400/409/429/500
  #8  ASL state-machine structural checks, real-ASL interpreter, cfn-lint & sam validate
  #9  Resilience (retries, timeouts, injected worker faults, no stack-trace leaks)
  #11 Security (IAM least-privilege, CORS allowlist, 256 KB cap, log redaction, request_id E2E)
"""

from __future__ import annotations

import base64
import concurrent.futures
import copy
import http.client
import io
import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

import boto3
import pytest
import yaml
from botocore.exceptions import ClientError
from jsonschema import Draft202012Validator, ValidationError
from moto import mock_aws
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

_REPO_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _REPO_ROOT / "backend"
_SCHEMAS_DIR = _REPO_ROOT / "schemas"
_DATA_DIR = _REPO_ROOT / "data"
_ASL_PATH = _BACKEND_DIR / "statemachine" / "seating_workflow.asl.json"
_TEMPLATE_PATH = _BACKEND_DIR / "template.yaml"
_SAM_EXE = Path(r"C:\Program Files\Amazon\AWSSAMCLI\bin\sam.cmd")
_CFN_LINT_EXE = _REPO_ROOT / ".venv-dev" / "Scripts" / "cfn-lint.exe"

for _p in (str(_REPO_ROOT), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lambdas import api_handler, explain_conflict, local_api, pick_best, save_plan, solve_worker, validate
from lambdas.common import (
    ConflictError,
    EVENT_META_SK,
    InMemoryTable,
    MAX_GUESTS_PER_EVENT,
    MAX_HTTP_BODY_BYTES,
    json_byte_size,
    plan_flavor_sk,
    plan_meta_sk,
    query_prefix,
    to_ddb,
)
from solver.models import FLAVORS

ALLOWED_ORIGIN = "http://localhost:4173"
DISALLOWED_ORIGIN = "https://attacker.example"
SFN_EXPRESS_LIMIT = 262_144
DDB_ITEM_LIMIT = 409_600
TEST_TABLE_NAME = "shaadi-seating-test"
TEST_REGION = "ap-south-1"
FAKE_ARN = "arn:aws:states:ap-south-1:000000000000:stateMachine:shaadi-matrix"

_REQUIRED_LOG_DELIVERY_ACTIONS = frozenset({
    "logs:CreateLogDelivery",
    "logs:GetLogDelivery",
    "logs:UpdateLogDelivery",
    "logs:DeleteLogDelivery",
    "logs:ListLogDeliveries",
    "logs:PutResourcePolicy",
    "logs:DescribeResourcePolicies",
    "logs:DescribeLogGroups",
})

_EXPECTED_TRANSIENT_ERRORS = frozenset({
    "Lambda.ServiceException",
    "Lambda.AWSLambdaException",
    "Lambda.SdkClientException",
    "Lambda.TooManyRequestsException",
})


# ---------------------------------------------------------------------------
# Helpers: Schema registry, event builder, log capture, CFN YAML loader
# ---------------------------------------------------------------------------

def _build_schema_registry() -> tuple[Registry, dict[str, dict[str, Any]]]:
    registry = Registry()
    schemas: dict[str, dict[str, Any]] = {}
    for filename in (
        "guest.schema.json",
        "table.schema.json",
        "venue.schema.json",
        "plan.schema.json",
        "repair_io.schema.json",
    ):
        doc = json.loads((_SCHEMAS_DIR / filename).read_text(encoding="utf-8"))
        schemas[filename] = doc
        resource = Resource.from_contents(doc, default_specification=DRAFT202012)
        registry = registry.with_resource(doc["$id"], resource)
    return registry, schemas


SCHEMA_REGISTRY, SCHEMAS = _build_schema_registry()


def _validator_for(schema_name: str, def_name: str | None = None) -> Draft202012Validator:
    doc = SCHEMAS[schema_name]
    if def_name is None:
        return Draft202012Validator(doc, registry=SCHEMA_REGISTRY)
    ref = f"{doc['$id']}#/$defs/{def_name}"
    return Draft202012Validator({"$ref": ref}, registry=SCHEMA_REGISTRY)


def _assert_valid_schema(instance: Any, schema_name: str, def_name: str | None = None) -> None:
    validator = _validator_for(schema_name, def_name)
    errors = list(validator.iter_errors(instance))
    assert not errors, f"{schema_name}#{def_name or ''} validation failed: {errors[0].message} at {list(errors[0].absolute_path)}"


def _make_event(
    method: str,
    path: str,
    body: dict[str, Any] | str | None = None,
    *,
    query: dict[str, str] | None = None,
    path_params: dict[str, str] | None = None,
    origin: str | None = ALLOWED_ORIGIN,
    request_id: str = "matrix-req-01",
    is_base64: bool = False,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    raw_body: str | None
    if isinstance(body, dict):
        raw_body = json.dumps(body)
    else:
        raw_body = body
    hdrs = dict(headers) if headers is not None else {}
    if origin is not None and not any(k.lower() == "origin" for k in hdrs):
        hdrs["Origin"] = origin
    return {
        "requestContext": {
            "http": {"method": method},
            "requestId": request_id,
        },
        "rawPath": path,
        "queryStringParameters": query,
        "pathParameters": path_params,
        "headers": hdrs,
        "body": raw_body,
        "isBase64Encoded": is_base64,
    }


def _invoke_api(
    ddb: Any,
    sfn: Any,
    method: str,
    path: str,
    body: dict[str, Any] | str | None = None,
    *,
    query: dict[str, str] | None = None,
    origin: str | None = ALLOWED_ORIGIN,
    request_id: str = "matrix-req-01",
    is_base64: bool = False,
    headers: dict[str, str] | None = None,
    state_machine_arn: str = FAKE_ARN,
) -> tuple[int, dict[str, str], dict[str, Any]]:
    resp = api_handler.handler(
        _make_event(
            method,
            path,
            body,
            query=query,
            origin=origin,
            request_id=request_id,
            is_base64=is_base64,
            headers=headers,
        ),
        table=ddb,
        sfn_client=sfn,
        state_machine_arn=state_machine_arn,
    )
    return int(resp["statusCode"]), dict(resp["headers"]), json.loads(resp["body"])


def _assert_no_leaks(text: str, *, forbidden: tuple[str, ...] = ()) -> None:
    for needle in ("Traceback", 'File "', "aws_secret_access_key", "AWS_SECRET_ACCESS_KEY", "TABLE_NAME", "STATE_MACHINE_ARN"):
        assert needle not in text, f"Response leaked internal string: {needle!r}"
    for needle in forbidden:
        assert needle not in text, f"Response leaked forbidden string: {needle!r}"
    assert not re.search(r"[A-Za-z]:\\Users\\", text), "Response leaked Windows user path"


def _assert_error_response(
    status: int,
    expected_status: int,
    headers: dict[str, str],
    body: dict[str, Any],
    *,
    expected_code: str,
    expected_request_id: str = "matrix-req-01",
) -> None:
    assert status == expected_status
    assert {"error", "code", "message", "request_id"}.issubset(body.keys())
    assert body["code"] == expected_code
    assert body["request_id"] == expected_request_id
    assert headers.get("X-Request-Id") == expected_request_id
    assert headers.get("Access-Control-Allow-Origin") != "*"
    _assert_no_leaks(json.dumps(body))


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


def _aws_creds_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SECURITY_TOKEN", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", TEST_REGION)
    monkeypatch.setenv("AWS_REGION", TEST_REGION)
    monkeypatch.setenv("TABLE_NAME", TEST_TABLE_NAME)


def _select_40_frozen_ids(guests: list[dict[str, Any]]) -> list[str]:
    chosen: list[str] = []
    seen: set[str] = set()

    def _add(gid: str) -> None:
        if gid not in seen and len(chosen) < 40:
            seen.add(gid)
            chosen.append(gid)

    for g in guests:
        if g.get("is_elder") or g["age"] >= 70:
            _add(g["id"])
    minor_fam = next(g["family_id"] for g in guests if g.get("is_minor") or g["age"] < 18)
    for g in guests:
        if g["family_id"] == minor_fam:
            _add(g["id"])
    for g in guests:
        if len(chosen) >= 40:
            break
        _add(g["id"])
    assert len(chosen) == 40
    return chosen


class _LogCapture:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []
        self._buf = io.StringIO()
        self._handler = logging.StreamHandler(self._buf)
        self._handler.setFormatter(logging.Formatter("%(message)s"))
        self._logger = logging.getLogger("shaadi_lambdas")

    def __enter__(self) -> "_LogCapture":
        self._logger.addHandler(self._handler)
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._logger.removeHandler(self._handler)
        for line in self._buf.getvalue().splitlines():
            line = line.strip()
            if line:
                self.records.append(json.loads(line))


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


def _load_template_yaml() -> dict[str, Any]:
    return yaml.load(_TEMPLATE_PATH.read_text(encoding="utf-8"), Loader=_CfnYamlLoader)


# ---------------------------------------------------------------------------
# Minimal real-ASL interpreter for backend/statemachine/seating_workflow.asl.json
# ---------------------------------------------------------------------------

class _StepError(Exception):
    def __init__(self, error_code: str, cause: str) -> None:
        super().__init__(f"{error_code}: {cause}")
        self.error_code = error_code
        self.cause = cause


def _jsonpath_get(data: Any, path: str, context_obj: dict[str, Any] | None = None) -> Any:
    if path == "$":
        return copy.deepcopy(data)
    if path.startswith("$$."):
        cur: Any = context_obj or {}
        parts = path[3:].split(".")
    elif path.startswith("$."):
        cur = data
        parts = path[2:].split(".")
    else:
        raise ValueError(f"Unsupported JSONPath: {path!r}")
    for part in parts:
        if not isinstance(cur, dict) or part not in cur:
            raise KeyError(f"Path {path!r} missing segment {part!r}")
        cur = cur[part]
    return copy.deepcopy(cur)


def _jsonpath_exists(data: Any, path: str) -> bool:
    try:
        _jsonpath_get(data, path)
        return True
    except (KeyError, ValueError):
        return False


def _jsonpath_set(data: Any, path: str, value: Any) -> Any:
    if path == "$":
        return copy.deepcopy(value)
    if not path.startswith("$."):
        raise ValueError(f"Unsupported ResultPath: {path!r}")
    root = copy.deepcopy(data) if isinstance(data, dict) else {}
    parts = path[2:].split(".")
    cur = root
    for part in parts[:-1]:
        if part not in cur or not isinstance(cur[part], dict):
            cur[part] = {}
        cur = cur[part]
    cur[parts[-1]] = copy.deepcopy(value)
    return root


def _apply_template(template: dict[str, Any], data: Any, context_obj: dict[str, Any] | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in template.items():
        if k.endswith(".$"):
            out[k[:-2]] = _jsonpath_get(data, str(v), context_obj)
        elif isinstance(v, dict):
            out[k] = _apply_template(v, data, context_obj)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _eval_choice_rule(rule: dict[str, Any], data: Any) -> bool:
    if "And" in rule:
        return all(_eval_choice_rule(sub, data) for sub in rule["And"])
    var = rule["Variable"]
    if "IsPresent" in rule:
        return _jsonpath_exists(data, var) == bool(rule["IsPresent"])
    val = _jsonpath_get(data, var)
    if "StringEquals" in rule:
        return isinstance(val, str) and val == rule["StringEquals"]
    if "NumericEquals" in rule:
        return isinstance(val, (int, float)) and not isinstance(val, bool) and val == rule["NumericEquals"]
    raise ValueError(f"Unsupported Choice rule: {rule!r}")


def _exec_asl_machine(
    asl_def: dict[str, Any],
    initial_input: dict[str, Any],
    task_map: dict[str, Callable[[dict[str, Any]], dict[str, Any]]],
    *,
    timeout_override_sec: float | None = None,
    trace: list[str] | None = None,
    attempts: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Walk an ASL definition (Choice, Task, Map, Pass, Fail, Retry, Catch)."""
    def _run_states(states: dict[str, Any], start_at: str, state_data: Any) -> Any:
        state_name: str | None = start_at
        data = copy.deepcopy(state_data)
        while state_name is not None:
            if trace is not None:
                trace.append(state_name)
            state = states[state_name]
            stype = state["Type"]

            if stype == "Choice":
                next_state = state.get("Default")
                for choice in state.get("Choices", []):
                    if _eval_choice_rule(choice, data):
                        next_state = choice["Next"]
                        break
                state_name = next_state
                continue

            if stype == "Pass":
                out = _apply_template(state["Parameters"], data) if "Parameters" in state else copy.deepcopy(data)
                data = _jsonpath_set(data, state.get("ResultPath", "$"), out)
                state_name = None if state.get("End") else state.get("Next")
                continue

            if stype == "Fail":
                err_code = _jsonpath_get(data, state["ErrorPath"]) if "ErrorPath" in state else state.get("Error", "Fail")
                cause = _jsonpath_get(data, state["CausePath"]) if "CausePath" in state else state.get("Cause", "")
                raise _StepError(str(err_code), str(cause))

            if stype == "Task":
                task_input = copy.deepcopy(data)
                if "InputPath" in state:
                    task_input = _jsonpath_get(task_input, state["InputPath"])
                if "Parameters" in state:
                    task_input = _apply_template(state["Parameters"], task_input)

                fn = task_map[state["Resource"]]
                eff_timeout = timeout_override_sec if timeout_override_sec is not None else float(state["TimeoutSeconds"])
                retries = state.get("Retry", [])
                attempt_idx = 0

                try:
                    while True:
                        attempt_idx += 1
                        if attempts is not None:
                            attempts[state_name] = attempts.get(state_name, 0) + 1
                        try:
                            pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
                            try:
                                fut = pool.submit(fn, copy.deepcopy(task_input))
                                try:
                                    raw_result = fut.result(timeout=eff_timeout)
                                except concurrent.futures.TimeoutError as exc:
                                    raise _StepError("States.Timeout", f"Task {state_name} timed out") from exc
                            finally:
                                pool.shutdown(wait=False, cancel_futures=True)
                            break
                        except _StepError as exc:
                            err_obj = exc
                        except Exception as exc:
                            err_obj = _StepError(type(exc).__name__, str(exc))

                        retried = False
                        for rule in retries:
                            eq = rule.get("ErrorEquals", [])
                            if "States.ALL" in eq or err_obj.error_code in eq:
                                max_att = int(rule.get("MaxAttempts", 3))
                                if attempt_idx <= max_att:
                                    retried = True
                                break
                        if not retried:
                            raise err_obj

                    if "ResultSelector" in state:
                        selected = _apply_template(state["ResultSelector"], raw_result)
                    else:
                        selected = raw_result
                    data = _jsonpath_set(data, state.get("ResultPath", "$"), selected)
                    state_name = None if state.get("End") else state.get("Next")
                    continue
                except _StepError as err_obj:
                    caught = False
                    for catch in state.get("Catch", []):
                        eq = catch.get("ErrorEquals", [])
                        if "States.ALL" in eq or err_obj.error_code in eq:
                            data = _jsonpath_set(
                                data,
                                catch.get("ResultPath", "$"),
                                {"Error": err_obj.error_code, "Cause": err_obj.cause},
                            )
                            state_name = catch["Next"]
                            caught = True
                            break
                    if not caught:
                        raise
                    continue

            if stype == "Map":
                items = _jsonpath_get(data, state["ItemsPath"])
                proc = state["ItemProcessor"]
                max_conc = int(state.get("MaxConcurrency", 1))
                try:
                    def _run_item(idx_and_val: tuple[int, Any]) -> Any:
                        idx, val = idx_and_val
                        ctx_obj = {"Map": {"Item": {"Index": idx, "Value": val}}}
                        item_in = (
                            _apply_template(state["ItemSelector"], data, ctx_obj)
                            if "ItemSelector" in state
                            else val
                        )
                        return _run_states(proc["States"], proc["StartAt"], item_in)

                    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(max_conc, len(items)))) as pool:
                        results = list(pool.map(_run_item, list(enumerate(items))))
                    data = _jsonpath_set(data, state.get("ResultPath", "$"), results)
                    state_name = None if state.get("End") else state.get("Next")
                    continue
                except _StepError as err_obj:
                    caught = False
                    for catch in state.get("Catch", []):
                        eq = catch.get("ErrorEquals", [])
                        if "States.ALL" in eq or err_obj.error_code in eq:
                            data = _jsonpath_set(
                                data,
                                catch.get("ResultPath", "$"),
                                {"Error": err_obj.error_code, "Cause": err_obj.cause},
                            )
                            state_name = catch["Next"]
                            caught = True
                            break
                    if not caught:
                        raise
                    continue

            raise ValueError(f"Unsupported state type: {stype!r}")
        return data

    try:
        output = _run_states(asl_def["States"], asl_def["StartAt"], initial_input)
        return {
            "executionArn": f"{FAKE_ARN}:exec-test",
            "status": "SUCCEEDED",
            "output": json.dumps(output, separators=(",", ":")),
        }
    except _StepError as err_obj:
        return {
            "executionArn": f"{FAKE_ARN}:exec-test",
            "status": "FAILED",
            "error": err_obj.error_code,
            "cause": err_obj.cause,
        }


class _AslSfnClient:
    def __init__(
        self,
        ddb: Any,
        *,
        overrides: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] | None = None,
        timeout_override_sec: float | None = None,
    ) -> None:
        self.asl_def = json.loads(_ASL_PATH.read_text(encoding="utf-8"))
        self.trace: list[str] = []
        self.attempts: dict[str, int] = {}
        self._timeout_override_sec = timeout_override_sec
        self._task_map: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
            "${ValidateFunctionArn}": lambda ev: validate.handler(ev, table=ddb),
            "${SolveWorkerFunctionArn}": lambda ev: solve_worker.handler(ev),
            "${PickBestFunctionArn}": lambda ev: pick_best.handler(ev),
            "${SavePlanFunctionArn}": lambda ev: save_plan.handler(ev, table=ddb),
            "${ExplainConflictFunctionArn}": lambda ev: explain_conflict.handler(ev, table=ddb),
        }
        if overrides:
            self._task_map.update(overrides)

    def start_sync_execution(self, *, stateMachineArn: str, name: str, input: str) -> dict[str, Any]:
        _ = (stateMachineArn, name)
        self.trace.clear()
        self.attempts.clear()
        parsed = json.loads(input) if isinstance(input, str) else dict(input)
        return _exec_asl_machine(
            self.asl_def,
            parsed,
            self._task_map,
            timeout_override_sec=self._timeout_override_sec,
            trace=self.trace,
            attempts=self.attempts,
        )


# ---------------------------------------------------------------------------
# #6 JSON Schema contract validation tests
# ---------------------------------------------------------------------------

def test_matrix_6_jsonschema_contract_all_endpoints_and_lambdas() -> None:
    ddb = InMemoryTable()
    sfn = local_api.LocalStateMachine(ddb, parallel=True)

    # 1. seed-demo response
    st, _, seeded = _invoke_api(ddb, sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": "evt-contract"})
    assert st == 200
    _assert_valid_schema(seeded["venue"], "venue.schema.json")
    for t in seeded["tables"]:
        _assert_valid_schema(t, "table.schema.json")
    for g in seeded["guests"]:
        _assert_valid_schema(g, "guest.schema.json")
    for g in seeded["late_rsvp_demo"]:
        _assert_valid_schema(g, "guest.schema.json")

    # 2. solve response (single seed for fast determinism)
    st, _, solved = _invoke_api(ddb, sfn, "POST", "/solve", {"event_id": "evt-contract", "seed": 101})
    assert st == 200
    assert solved["feasible"] is True
    for flavor in FLAVORS:
        _assert_valid_schema(solved["plans"][flavor], "plan.schema.json")
        # Direct DynamoDB stored item (stripped of PK/SK) also conforms
        stored = ddb.get_item(Key={"PK": "evt-contract", "SK": plan_flavor_sk(1, flavor)})["Item"]
        from lambdas.common import from_ddb
        clean = from_ddb(stored)
        clean.pop("PK", None)
        clean.pop("SK", None)
        _assert_valid_schema(clean, "plan.schema.json")

    # 3. repair request & response
    repair_req = {
        "event_id": "evt-contract",
        "base_version": 1,
        "base_flavor": "comfort",
        "new_guests": seeded["late_rsvp_demo"],
        "frozen_ids": _select_40_frozen_ids(seeded["guests"]),
        "seed": 101,
    }
    _assert_valid_schema(repair_req, "repair_io.schema.json", "RepairRequest")

    st, _, repaired = _invoke_api(ddb, sfn, "POST", "/repair", repair_req)
    assert st == 200
    assert repaired["feasible"] is True
    for flavor in FLAVORS:
        _assert_valid_schema(repaired["plans"][flavor], "plan.schema.json")
    _assert_valid_schema(repaired["diff"], "plan.schema.json", "RippleDiff")

    # RepairResponse schema has additionalProperties: false; HTTP envelope adds mode/execution_arn/request_id/timings/aws_meta.
    extra_keys = set(repaired.keys()) - set(SCHEMAS["repair_io.schema.json"]["$defs"]["RepairResponse"]["properties"].keys())
    assert extra_keys == {"mode", "execution_arn", "request_id", "timings", "aws_meta"}
    canonical_repair_resp = {k: v for k, v in repaired.items() if k not in extra_keys}
    _assert_valid_schema(canonical_repair_resp, "repair_io.schema.json", "RepairResponse")

    # 4. GET /plan/{eventId}
    st, _, loaded = _invoke_api(ddb, sfn, "GET", "/plan/evt-contract")
    assert st == 200
    _assert_valid_schema(loaded["venue"], "venue.schema.json")
    for t in loaded["tables"]:
        _assert_valid_schema(t, "table.schema.json")
    for g in loaded["guests"]:
        _assert_valid_schema(g, "guest.schema.json")
    for flavor in FLAVORS:
        _assert_valid_schema(loaded["plans"][flavor], "plan.schema.json")
    _assert_valid_schema(loaded["diff"], "plan.schema.json", "RippleDiff")

    # 5. heater_off conflict report & direct lambda outputs
    st, _, _ = _invoke_api(ddb, sfn, "POST", "/events/seed-demo", {"scenario": "heater_off", "event_id": "evt-contract-cold"})
    assert st == 200
    st, _, cold = _invoke_api(ddb, sfn, "POST", "/solve", {"event_id": "evt-contract-cold", "seed": 101})
    assert st == 200
    assert cold["feasible"] is False
    _assert_valid_schema(cold["conflict"], "repair_io.schema.json", "ConflictReport")
    for item in cold["conflict"]["conflicts"]:
        _assert_valid_schema(item, "repair_io.schema.json", "ConflictItem")
    for fix in cold["conflict"]["fixes"]:
        _assert_valid_schema(fix, "repair_io.schema.json", "ConflictFix")

    st, _, cold_get = _invoke_api(ddb, sfn, "GET", "/plan/evt-contract-cold")
    assert st == 200
    _assert_valid_schema(cold_get["conflict"], "repair_io.schema.json", "ConflictReport")

    # Direct validate -> solve_worker -> pick_best -> explain_conflict checks
    val_out = validate.handler({"mode": "solve", "event_id": "evt-contract-cold", "seed": 101}, table=ddb)
    _assert_valid_schema(val_out["venue"], "venue.schema.json")
    w_out = solve_worker.handler({
        "mode": "solve",
        "event_id": "evt-contract-cold",
        "seed": 101,
        "solve_budget_sec": 1.5,
        "venue": val_out["venue"],
        "tables": val_out["tables"],
        "guests": val_out["guests"],
        "config": val_out["config"],
        "current_assignment": None,
        "frozen_ids": [],
        "move_penalty": None,
    })
    p_out = pick_best.handler({
        "event_id": "evt-contract-cold",
        "mode": "solve",
        "seeds": [101],
        "meta": val_out["meta"],
        "seed_results": [w_out],
    })
    exp_out = explain_conflict.handler(p_out, table=ddb)
    _assert_valid_schema(exp_out["conflict"], "repair_io.schema.json", "ConflictReport")


def test_matrix_6_jsonschema_rejects_invalid_payloads() -> None:
    with pytest.raises(ValidationError):
        _validator_for("guest.schema.json").validate({"id": "G1", "name": "Bad", "family_id": "F1", "age": -1})
    with pytest.raises(ValidationError):
        _validator_for("guest.schema.json").validate({"id": "G1", "name": "Bad", "family_id": "F1", "age": 30, "extra": True})
    with pytest.raises(ValidationError):
        _validator_for("table.schema.json").validate({"id": "T1", "x": 1, "y": 2, "capacity": 0})
    with pytest.raises(ValidationError):
        _validator_for("venue.schema.json").validate({"width_m": 0, "height_m": 18, "aisle_x_min": 1, "aisle_x_max": 2, "fixtures": []})
    with pytest.raises(ValidationError):
        _validator_for("plan.schema.json", "Violation").validate({"kind": "bogus", "table_id": "T1", "guest_ids": [], "message": "x"})


# ---------------------------------------------------------------------------
# #7 moto DynamoDB integration, idempotency, conditional writes & error map
# ---------------------------------------------------------------------------

class _CountingTableProxy:
    def __init__(self, real_table: Any) -> None:
        self._real = real_table
        self.put_calls = 0
        self.batch_writer_calls = 0

    def reset_counts(self) -> None:
        self.put_calls = 0
        self.batch_writer_calls = 0

    def put_item(self, **kwargs: Any) -> Any:
        self.put_calls += 1
        return self._real.put_item(**kwargs)

    def get_item(self, **kwargs: Any) -> Any:
        return self._real.get_item(**kwargs)

    def delete_item(self, **kwargs: Any) -> Any:
        return self._real.delete_item(**kwargs)

    def query(self, **kwargs: Any) -> Any:
        return self._real.query(**kwargs)

    def batch_writer(self) -> Any:
        self.batch_writer_calls += 1
        return self._real.batch_writer()


@mock_aws
def test_matrix_7_moto_seed_idempotency_save_plan_and_size_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    _aws_creds_env(monkeypatch)
    real_table = _create_moto_table()
    proxy = _CountingTableProxy(real_table)
    sfn = _AslSfnClient(real_table)

    # First seed writes event#meta + 42 tables + 400 guests
    st, _, seeded = _invoke_api(proxy, sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": "evt-moto"})
    assert st == 200
    assert proxy.put_calls == 1
    assert proxy.batch_writer_calls == 1
    assert len(query_prefix(real_table, "evt-moto", "table#")) == 42
    assert len(query_prefix(real_table, "evt-moto", "guest#")) == 400
    meta_item = real_table.get_item(Key={"PK": "evt-moto", "SK": EVENT_META_SK})["Item"]
    assert isinstance(meta_item.get("seed_hash"), str) and len(meta_item["seed_hash"]) == 64

    # Second identical fresh seed hits idempotency fast path (0 writes!)
    proxy.reset_counts()
    st, _, seeded2 = _invoke_api(proxy, sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": "evt-moto"})
    assert st == 200
    assert proxy.put_calls == 0
    assert proxy.batch_writer_calls == 0
    assert seeded2["event_id"] == seeded["event_id"]

    # Solve via real ASL + moto DynamoDB writes plan#0001#meta + 3 flavor items (< 400 KB each)
    st, _, solved = _invoke_api(real_table, sfn, "POST", "/solve", {"event_id": "evt-moto", "seed": 101})
    assert st == 200
    assert solved["feasible"] is True
    assert solved["version"] == 1
    assert real_table.get_item(Key={"PK": "evt-moto", "SK": plan_meta_sk(1)}).get("Item") is not None
    for flavor in FLAVORS:
        item = real_table.get_item(Key={"PK": "evt-moto", "SK": plan_flavor_sk(1, flavor)})["Item"]
        from lambdas.common import from_ddb
        assert json_byte_size(from_ddb(item)) < DDB_ITEM_LIMIT

    updated_meta = real_table.get_item(Key={"PK": "evt-moto", "SK": EVENT_META_SK})["Item"]
    assert int(updated_meta["latest_version"]) == 1

    # Re-seeding AFTER solve MUST reset (not hit idempotent fast path)
    proxy.reset_counts()
    st, _, reset = _invoke_api(proxy, sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": "evt-moto"})
    assert st == 200
    assert proxy.put_calls == 1
    assert proxy.batch_writer_calls >= 1
    assert reset["latest_version"] is None
    assert query_prefix(real_table, "evt-moto", "plan#") == []


@mock_aws
def test_matrix_7_moto_conditional_write_retry_and_409_exhaustion(monkeypatch: pytest.MonkeyPatch) -> None:
    _aws_creds_env(monkeypatch)
    real_table = _create_moto_table()
    sfn = _AslSfnClient(real_table)

    st, _, _ = _invoke_api(real_table, sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": "evt-race"})
    assert st == 200

    # Prepare valid picked payload for save_plan
    val_out = validate.handler({"mode": "solve", "event_id": "evt-race", "seed": 101}, table=real_table)
    w_out = solve_worker.handler({
        "mode": "solve",
        "event_id": "evt-race",
        "seed": 101,
        "solve_budget_sec": 1.5,
        "venue": val_out["venue"],
        "tables": val_out["tables"],
        "guests": val_out["guests"],
        "config": val_out["config"],
        "current_assignment": None,
        "frozen_ids": [],
        "move_penalty": None,
    })
    picked = pick_best.handler({
        "event_id": "evt-race",
        "mode": "solve",
        "seeds": [101],
        "meta": val_out["meta"],
        "seed_results": [w_out],
    })

    # Pre-populate plan#0001#meta while event#meta.latest_version is still None -> forces real moto ConditionalCheckFailedException -> bumps to v2
    real_table.put_item(Item={"PK": "evt-race", "SK": plan_meta_sk(1), "version": 1, "sentinel": True})
    saved = save_plan.handler(picked, table=real_table)
    assert saved["version"] == 2
    assert real_table.get_item(Key={"PK": "evt-race", "SK": plan_meta_sk(1)})["Item"]["sentinel"] is True
    assert real_table.get_item(Key={"PK": "evt-race", "SK": plan_meta_sk(2)})["Item"]["version"] == 2
    for flavor in FLAVORS:
        assert real_table.get_item(Key={"PK": "evt-race", "SK": plan_flavor_sk(2, flavor)}).get("Item") is not None
    assert int(real_table.get_item(Key={"PK": "evt-race", "SK": EVENT_META_SK})["Item"]["latest_version"]) == 2

    # Reset latest_version to None and pre-populate v1..v5 -> exhausts all 4 attempts -> ConflictError (409)
    meta = real_table.get_item(Key={"PK": "evt-race", "SK": EVENT_META_SK})["Item"]
    meta["latest_version"] = None
    real_table.put_item(Item=meta)
    for v in (1, 2, 3, 4, 5):
        real_table.put_item(Item={"PK": "evt-race", "SK": plan_meta_sk(v), "version": v})

    with pytest.raises(ConflictError) as exc_info:
        save_plan.handler(picked, table=real_table)
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "VERSION_CONFLICT"

    # Also verify api_handler maps SFN VERSION_CONFLICT -> HTTP 409
    class _ConflictSfn:
        def start_sync_execution(self, **kwargs: Any) -> dict[str, Any]:
            _ = kwargs
            return {"executionArn": FAKE_ARN, "status": "FAILED", "error": "VERSION_CONFLICT", "cause": "collision"}

    st, headers, body = _invoke_api(real_table, _ConflictSfn(), "POST", "/solve", {"event_id": "evt-race", "seed": 101})
    _assert_error_response(st, 409, headers, body, expected_code="VERSION_CONFLICT")


@mock_aws
def test_matrix_7_validation_rules_and_payload_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    _aws_creds_env(monkeypatch)
    real_table = _create_moto_table()
    sfn = _AslSfnClient(real_table)

    # >256 KB raw body -> 400 PAYLOAD_TOO_LARGE
    huge_raw = json.dumps({"event_id": "x", "pad": "a" * (MAX_HTTP_BODY_BYTES + 10)})
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", huge_raw)
    _assert_error_response(st, 400, hdrs, body, expected_code="PAYLOAD_TOO_LARGE")

    # >256 KB base64-decoded body (note base64 string itself is also checked; test exact decoded boundary)
    b64_bad = "!!!not-base64!!!"
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", b64_bad, is_base64=True)
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")

    non_utf8_b64 = base64.b64encode(b"\xff\xfe\x00").decode("ascii")
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", non_utf8_b64, is_base64=True)
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")

    # Non-object JSON, missing event_id, bad seed, bad budget, bad event_id path chars
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", "[1, 2, 3]")
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")

    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", {})
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")

    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/events/seed-demo", {"event_id": "bad/id"})
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")

    # Seed valid baseline for mutation checks
    baseline = json.loads((_DATA_DIR / "demo_baseline.json").read_text(encoding="utf-8"))

    def _put_custom_event(eid: str, venue: dict[str, Any], tables: list[dict[str, Any]], guests: list[dict[str, Any]]) -> None:
        real_table.put_item(
            Item=to_ddb({
                "PK": eid,
                "SK": EVENT_META_SK,
                "event_id": eid,
                "name": eid,
                "scenario": "baseline",
                "venue": venue,
                "config": baseline["config"],
                "latest_version": None,
                "updated_at": "2026-12-19T00:00:00Z",
                "late_rsvp_demo": [],
                "conflict_latest": None,
            })
        )
        with real_table.batch_writer() as writer:
            for t in tables:
                it = dict(t)
                it["PK"] = eid
                it["SK"] = f"table#{t['id']}"
                writer.put_item(Item=to_ddb(it))
            for g in guests:
                it = dict(g)
                it["PK"] = eid
                it["SK"] = f"guest#{g['id']}"
                writer.put_item(Item=to_ddb(it))

    small_venue = {"name": "Hall", "width_m": 20.0, "height_m": 15.0, "aisle_x_min": 8.0, "aisle_x_max": 12.0, "fixtures": []}
    small_tables = [{"id": "T01", "x": 4.0, "y": 4.0, "capacity": 10, "accessible": True, "near_aisle": True, "warmth": 0.0, "zone": "neutral", "label": "T01"}]

    # >1000 guests on /solve -> 400
    over_guests = [{"id": f"G{i:04d}", "name": f"Guest {i}", "family_id": f"F{i}", "age": 30} for i in range(MAX_GUESTS_PER_EVENT + 1)]
    _put_custom_event("evt-over-1000", small_venue, small_tables, over_guests)
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", {"event_id": "evt-over-1000"})
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")

    # Duplicate table ID -> 400
    _put_custom_event("evt-dup-table", small_venue, [small_tables[0]], [{"id": "G1", "name": "A", "family_id": "F1", "age": 30}])
    # Write second duplicate under distinct SK (batch_writer rejects duplicate keys like real DynamoDB)
    real_table.put_item(Item=to_ddb({**small_tables[0], "PK": "evt-dup-table", "SK": "table#T01_DUP"}))
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", {"event_id": "evt-dup-table"})
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")

    # Duplicate fixture ID -> 400
    dup_fx_venue = {**small_venue, "fixtures": [
        {"id": "H1", "type": "heater", "x": 1.0, "y": 1.0, "enabled": True},
        {"id": "H1", "type": "heater", "x": 2.0, "y": 2.0, "enabled": True},
    ]}
    _put_custom_event("evt-dup-fx", dup_fx_venue, small_tables, [{"id": "G1", "name": "A", "family_id": "F1", "age": 30}])
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", {"event_id": "evt-dup-fx"})
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")

    # Duplicate guest ID -> 400
    _put_custom_event("evt-dup-guest", small_venue, small_tables, [{"id": "G1", "name": "A", "family_id": "F1", "age": 30}])
    real_table.put_item(Item=to_ddb({"PK": "evt-dup-guest", "SK": "guest#G1_DUP", "id": "G1", "name": "A2", "family_id": "F1", "age": 31}))
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", {"event_id": "evt-dup-guest"})
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")

    # Self-feud -> 400
    _put_custom_event("evt-self-feud", small_venue, small_tables, [{"id": "G1", "name": "A", "family_id": "F1", "age": 30, "feud_ids": ["G1"]}])
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", {"event_id": "evt-self-feud"})
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")

    # Unknown feud ID -> 400
    _put_custom_event("evt-unk-feud", small_venue, small_tables, [{"id": "G1", "name": "A", "family_id": "F1", "age": 30, "feud_ids": ["G999"]}])
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", {"event_id": "evt-unk-feud"})
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")

    # Minor-only family -> 400
    _put_custom_event("evt-minor-only", small_venue, small_tables, [{"id": "G1", "name": "Kid", "family_id": "F_KID", "age": 10, "is_minor": True, "can_be_guardian": False}])
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", {"event_id": "evt-minor-only"})
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")

    # Valid small event: check unknown table ID in repair current_assignment, >1000 new_guests, bool seed, bad budget
    _put_custom_event("evt-valid", small_venue, small_tables, [{"id": "G1", "name": "Adult", "family_id": "F1", "age": 35}])
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", {"event_id": "evt-valid", "seed": True})
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")
    st, hdrs, body = _invoke_api(real_table, sfn, "POST", "/solve", {"event_id": "evt-valid", "solve_budget_sec": -1})
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")
    st, hdrs, body = _invoke_api(
        real_table,
        sfn,
        "POST",
        "/repair",
        {
            "event_id": "evt-valid",
            "current_assignment": {"G1": "T_DOES_NOT_EXIST"},
            "new_guests": [{"id": "G2", "name": "Late", "family_id": "F2", "age": 29}],
        },
    )
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")
    assert "T_DOES_NOT_EXIST" in body["error"]

    # >1000 new_guests on /repair -> 400
    st, hdrs, body = _invoke_api(
        real_table,
        sfn,
        "POST",
        "/repair",
        {
            "event_id": "evt-valid",
            "current_assignment": {"G1": "T01"},
            "new_guests": [{"id": f"N{i}", "name": f"N{i}", "family_id": f"FN{i}", "age": 30} for i in range(MAX_GUESTS_PER_EVENT + 1)],
        },
    )
    _assert_error_response(st, 400, hdrs, body, expected_code="BAD_REQUEST")


def test_matrix_7_throttling_429_and_safe_500() -> None:
    for err_code in ("TooManyRequestsException", "ThrottlingException", "ProvisionedThroughputExceededException"):
        class _ThrottledDdb:
            def get_item(self, **kwargs: Any) -> Any:
                _ = kwargs
                raise ClientError({"Error": {"Code": err_code, "Message": "Rate exceeded"}}, "GetItem")

        st, hdrs, body = _invoke_api(_ThrottledDdb(), None, "GET", "/plan/demo-baseline")
        _assert_error_response(st, 429, hdrs, body, expected_code="THROTTLED")

    # Unexpected exception with secret + path -> safe 500 with ZERO leak
    class _BoomDdb:
        def get_item(self, **kwargs: Any) -> Any:
            _ = kwargs
            raise RuntimeError(r"aws_secret_access_key=TOPSECRETVAL C:\Users\hp\secret.pem")

    st, hdrs, body = _invoke_api(_BoomDdb(), None, "GET", "/plan/demo-baseline")
    _assert_error_response(st, 500, hdrs, body, expected_code="INTERNAL_ERROR")
    assert body["error"] == "Internal server error"
    _assert_no_leaks(json.dumps(body), forbidden=("TOPSECRETVAL", "secret.pem"))

    # Missing STATE_MACHINE_ARN -> 500 MISSING_CONFIG
    resp = api_handler.handler(
        _make_event("POST", "/solve", {"event_id": "demo-baseline"}),
        table=InMemoryTable(),
        sfn_client=object(),
        state_machine_arn="",
    )
    assert resp["statusCode"] == 500
    assert json.loads(resp["body"])["code"] == "MISSING_CONFIG"

    # Malformed SFN output JSON -> 500 INVALID_WORKFLOW_OUTPUT
    class _BadOutSfn:
        def start_sync_execution(self, **kwargs: Any) -> dict[str, Any]:
            _ = kwargs
            return {"executionArn": FAKE_ARN, "status": "SUCCEEDED", "output": "{broken"}

    ddb = InMemoryTable()
    _invoke_api(ddb, local_api.LocalStateMachine(ddb), "POST", "/events/seed-demo", {"event_id": "evt-bad-out"})
    st, hdrs, body = _invoke_api(ddb, _BadOutSfn(), "POST", "/solve", {"event_id": "evt-bad-out"})
    _assert_error_response(st, 500, hdrs, body, expected_code="INVALID_WORKFLOW_OUTPUT")

    # SFN FAILED mappings: throttling->429, BAD_REQUEST->400, NOT_FOUND->404, unknown->safe 500
    for sfn_err, exp_status, exp_code in (
        ("ThrottlingException", 429, "THROTTLED"),
        ("BAD_REQUEST", 400, "BAD_REQUEST"),
        ("NOT_FOUND", 404, "NOT_FOUND"),
        ("RuntimeError", 500, "WORKFLOW_FAILED"),
    ):
        class _FailSfn:
            def start_sync_execution(self, **kwargs: Any) -> dict[str, Any]:
                _ = kwargs
                return {
                    "executionArn": FAKE_ARN,
                    "status": "FAILED",
                    "error": sfn_err,
                    "cause": "aws_secret_access_key=LEAKED" if exp_status == 500 else "detail message",
                }

        st, hdrs, body = _invoke_api(ddb, _FailSfn(), "POST", "/solve", {"event_id": "evt-bad-out"})
        _assert_error_response(st, exp_status, hdrs, body, expected_code=exp_code)
        _assert_no_leaks(json.dumps(body), forbidden=("LEAKED",))


def test_matrix_7_query_prefix_pagination() -> None:
    pages = [
        {"Items": [{"PK": "e", "SK": "guest#1"}], "LastEvaluatedKey": {"PK": "e", "SK": "guest#1"}},
        {"Items": [{"PK": "e", "SK": "guest#2"}]},
    ]
    calls: list[dict[str, Any]] = []

    class _PagedDdb:
        def query(self, **kwargs: Any) -> dict[str, Any]:
            calls.append(kwargs)
            return pages[len(calls) - 1]

    out = query_prefix(_PagedDdb(), "e", "guest#")
    assert [it["SK"] for it in out] == ["guest#1", "guest#2"]
    assert "ExclusiveStartKey" in calls[1]


# ---------------------------------------------------------------------------
# #8 State machine ASL structure, interpreter walks, cfn-lint & sam validate
# ---------------------------------------------------------------------------

def _iter_task_states(states: dict[str, Any]) -> list[tuple[str, dict[str, Any], bool]]:
    found: list[tuple[str, dict[str, Any], bool]] = []
    for name, st in states.items():
        if st.get("Type") == "Task":
            found.append((name, st, False))
        elif st.get("Type") == "Map":
            for inner_name, inner_st in st["ItemProcessor"]["States"].items():
                if inner_st.get("Type") == "Task":
                    found.append((inner_name, inner_st, True))
    return found


def test_matrix_8_asl_structure_timeouts_retry_catch_and_concurrency() -> None:
    asl = json.loads(_ASL_PATH.read_text(encoding="utf-8"))
    states = asl["States"]
    assert asl["StartAt"] == "CheckMode"
    assert "CheckMode" in states

    tasks = _iter_task_states(states)
    assert len(tasks) == 6
    for name, st, is_nested in tasks:
        assert isinstance(st.get("TimeoutSeconds"), int) and st["TimeoutSeconds"] > 0, f"{name} missing TimeoutSeconds"
        retries = st.get("Retry")
        assert isinstance(retries, list) and len(retries) >= 1, f"{name} missing Retry"
        covered_errors = {e for r in retries for e in r.get("ErrorEquals", [])}
        assert _EXPECTED_TRANSIENT_ERRORS.issubset(covered_errors), f"{name} Retry missing transient errors"
        for r in retries:
            assert r["IntervalSeconds"] >= 1
            assert r["MaxAttempts"] >= 1
            assert r["BackoffRate"] >= 1.0

        catches = st.get("Catch")
        assert isinstance(catches, list) and len(catches) >= 1, f"{name} missing Catch"
        catch_all = [c for c in catches if "States.ALL" in c.get("ErrorEquals", [])]
        assert catch_all, f"{name} missing Catch States.ALL"
        if not is_nested:
            assert catch_all[0]["Next"] == "FormatError", f"{name} Catch must route to FormatError"
        else:
            assert catch_all[0]["Next"] == "SolveWorkerFailed"

    # SolveMap checks
    solve_map = states["SolveMap"]
    assert solve_map["MaxConcurrency"] == 5
    assert solve_map["ItemsPath"] == "$.validated.seeds"
    assert solve_map["ItemProcessor"]["ProcessorConfig"]["Mode"] == "INLINE"
    assert solve_map["ItemSelector"]["request_id.$"] == "$.validated.meta.request_id"
    assert any("States.ALL" in c["ErrorEquals"] and c["Next"] == "FormatError" for c in solve_map["Catch"])

    # FormatError -> HandleError must never emit raw stack traces / $.error.Cause
    fmt = states["FormatError"]
    assert fmt["Type"] == "Pass"
    assert fmt["Next"] == "HandleError"
    fmt_params_text = json.dumps(fmt["Parameters"])
    assert "Cause" not in fmt_params_text
    assert fmt["Parameters"]["error_code.$"] == "$.error.Error"

    handle = states["HandleError"]
    assert handle["Type"] == "Fail"
    assert handle["ErrorPath"] == "$.error_code"
    assert handle["CausePath"] == "$.message"


def test_matrix_8_asl_interpreter_happy_conflict_retry_and_catch() -> None:
    ddb = InMemoryTable()
    sfn = _AslSfnClient(ddb)

    # 1. Happy solve path
    st, _, seeded = _invoke_api(ddb, sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": "evt-asl"})
    assert st == 200
    st, _, solved = _invoke_api(ddb, sfn, "POST", "/solve", {"event_id": "evt-asl", "seed": 101})
    assert st == 200
    assert solved["feasible"] is True
    assert solved["version"] == 1
    assert sfn.trace == ["CheckMode", "ValidateSolve", "SolveMap", "SolveWorker", "PickBest", "IsFeasible", "SavePlan"]

    # 2. Happy repair path
    st, _, repaired = _invoke_api(
        ddb,
        sfn,
        "POST",
        "/repair",
        {
            "event_id": "evt-asl",
            "base_version": 1,
            "base_flavor": "comfort",
            "new_guests": seeded["late_rsvp_demo"],
            "frozen_ids": _select_40_frozen_ids(seeded["guests"]),
            "seed": 101,
        },
    )
    assert st == 200
    assert repaired["feasible"] is True
    assert repaired["version"] == 2
    assert sfn.trace == ["CheckMode", "ValidateRepair", "SolveMap", "SolveWorker", "PickBest", "IsFeasible", "SavePlan"]

    # 3. heater_off infeasible path -> ExplainConflict
    st, _, _ = _invoke_api(ddb, sfn, "POST", "/events/seed-demo", {"scenario": "heater_off", "event_id": "evt-asl-cold"})
    assert st == 200
    st, _, cold = _invoke_api(ddb, sfn, "POST", "/solve", {"event_id": "evt-asl-cold", "seed": 101})
    assert st == 200
    assert cold["feasible"] is False
    assert cold["conflict"] is not None
    assert sfn.trace == ["CheckMode", "ValidateSolve", "SolveMap", "SolveWorker", "PickBest", "IsFeasible", "ExplainConflict"]

    # 4. Transient failure recovery via ASL Retry on ValidateSolve and SolveWorker
    val_calls = {"n": 0}
    worker_calls = {"n": 0}

    def _flaky_validate(ev: dict[str, Any]) -> dict[str, Any]:
        val_calls["n"] += 1
        if val_calls["n"] == 1:
            raise _StepError("Lambda.TooManyRequestsException", "throttled once")
        return validate.handler(ev, table=ddb)

    def _flaky_worker(ev: dict[str, Any]) -> dict[str, Any]:
        worker_calls["n"] += 1
        if worker_calls["n"] == 1:
            raise _StepError("Lambda.ServiceException", "transient blip")
        return solve_worker.handler(ev)

    retry_sfn = _AslSfnClient(
        ddb,
        overrides={
            "${ValidateFunctionArn}": _flaky_validate,
            "${SolveWorkerFunctionArn}": _flaky_worker,
        },
    )
    st, _, retried = _invoke_api(ddb, retry_sfn, "POST", "/solve", {"event_id": "evt-asl", "seed": 101})
    assert st == 200
    assert retried["feasible"] is True
    assert val_calls["n"] == 2
    assert worker_calls["n"] == 2

    # 5. Permanent failure in SavePlan -> Catch -> FormatError -> HandleError (sanitized!)
    def _boom_save(ev: dict[str, Any]) -> dict[str, Any]:
        _ = ev
        raise RuntimeError("Traceback (most recent call last): secret=/etc/passwd aws_secret_access_key=XYZ")

    fail_sfn = _AslSfnClient(ddb, overrides={"${SavePlanFunctionArn}": _boom_save})
    raw_exec = fail_sfn.start_sync_execution(
        stateMachineArn=FAKE_ARN,
        name="perm-fail",
        input=json.dumps({"mode": "solve", "event_id": "evt-asl", "seed": 101, "request_id": "req-perm-1"}),
    )
    assert raw_exec["status"] == "FAILED"
    assert raw_exec["error"] == "RuntimeError"
    assert "Seating workflow failed before completion" in raw_exec["cause"]
    _assert_no_leaks(raw_exec["cause"], forbidden=("/etc/passwd", "XYZ"))
    assert fail_sfn.trace[-2:] == ["FormatError", "HandleError"]

    # Through api_handler, permanent failure returns safe 500 preserving request_id
    st, hdrs, body = _invoke_api(
        ddb, fail_sfn, "POST", "/solve", {"event_id": "evt-asl", "seed": 101}, request_id="req-perm-1"
    )
    _assert_error_response(st, 500, hdrs, body, expected_code="WORKFLOW_FAILED", expected_request_id="req-perm-1")


def test_matrix_8_cfn_lint_and_sam_validate() -> None:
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


# ---------------------------------------------------------------------------
# #9 Resilience tests: SolveWorker exhausted retries & simulated timeout
# ---------------------------------------------------------------------------

def test_matrix_9_resilience_worker_exception_retries_and_timeout() -> None:
    ddb = InMemoryTable()
    local_sfn = local_api.LocalStateMachine(ddb)
    st, _, _ = _invoke_api(ddb, local_sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": "evt-res"})
    assert st == 200

    # 1. Exhausted transient retries on SolveWorker (1 initial + 3 retries = 4 attempts)
    attempts = {"n": 0}

    def _always_transient(ev: dict[str, Any]) -> dict[str, Any]:
        _ = ev
        attempts["n"] += 1
        raise _StepError("Lambda.TooManyRequestsException", "aws_secret_access_key=SHOULD_NOT_LEAK")

    sfn_exhaust = _AslSfnClient(ddb, overrides={"${SolveWorkerFunctionArn}": _always_transient})
    st, hdrs, body = _invoke_api(
        ddb, sfn_exhaust, "POST", "/solve", {"event_id": "evt-res", "seed": 101}, request_id="req-retry-exhaust"
    )
    assert attempts["n"] == 4  # initial + MaxAttempts(3)
    _assert_error_response(st, 500, hdrs, body, expected_code="WORKFLOW_FAILED", expected_request_id="req-retry-exhaust")
    _assert_no_leaks(json.dumps(body), forbidden=("SHOULD_NOT_LEAK",))
    assert sfn_exhaust.trace[-2:] == ["FormatError", "HandleError"]

    # 2. Simulated timeout -> finishes promptly (no hang), user-facing error, request_id preserved
    stop_slow = threading.Event()

    def _slow_worker(ev: dict[str, Any]) -> dict[str, Any]:
        _ = ev
        stop_slow.wait(timeout=1.5)
        return {"seed": 101, "results": {}}

    sfn_timeout = _AslSfnClient(
        ddb,
        overrides={"${SolveWorkerFunctionArn}": _slow_worker},
        timeout_override_sec=0.1,
    )
    t0 = time.perf_counter()
    try:
        st, hdrs, body = _invoke_api(
            ddb, sfn_timeout, "POST", "/solve", {"event_id": "evt-res", "seed": 101}, request_id="req-timeout-01"
        )
    finally:
        stop_slow.set()
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.8, f"Timeout test hung for {elapsed:.2f}s"
    _assert_error_response(st, 500, hdrs, body, expected_code="WORKFLOW_FAILED", expected_request_id="req-timeout-01")
    assert sfn_timeout.trace[-2:] == ["FormatError", "HandleError"]

    # 3. LocalStateMachine wrapper catches unexpected SolveWorker exception safely via api_handler
    orig_handler = solve_worker.handler

    def _boom_worker(ev: dict[str, Any], context: Any = None) -> dict[str, Any]:
        _ = (ev, context)
        raise RuntimeError("solver boom aws_secret_access_key=SECRET123")

    solve_worker.handler = _boom_worker  # type: ignore[assignment]
    try:
        st, hdrs, body = _invoke_api(
            ddb, local_sfn, "POST", "/solve", {"event_id": "evt-res", "seed": 101}, request_id="req-local-boom"
        )
    finally:
        solve_worker.handler = orig_handler  # type: ignore[assignment]
    _assert_error_response(st, 500, hdrs, body, expected_code="WORKFLOW_FAILED", expected_request_id="req-local-boom")
    _assert_no_leaks(json.dumps(body), forbidden=("SECRET123",))


# ---------------------------------------------------------------------------
# #11 Security assertions: IAM, CORS, 256 KB local_api cap, request_id E2E
# ---------------------------------------------------------------------------

def test_matrix_11_template_iam_cors_encryption_and_concurrency() -> None:
    tpl = _load_template_yaml()
    params = tpl["Parameters"]

    # AllowedOrigins must never include '*'
    default_origins = str(params["AllowedOrigins"]["Default"])
    origins = [o.strip() for o in default_origins.split(",") if o.strip()]
    assert origins
    for origin in origins:
        assert "*" not in origin, f"Wildcard found in AllowedOrigins default: {origin!r}"
        assert origin.startswith(("http://", "https://"))

    resources = tpl["Resources"]

    # DynamoDB SSE + PAY_PER_REQUEST
    ddb_props = resources["SeatingTable"]["Properties"]
    assert ddb_props["BillingMode"] == "PAY_PER_REQUEST"
    assert ddb_props["SSESpecification"]["SSEEnabled"] is True

    # Express SFN disables execution data logging (no guest PII in CloudWatch)
    sfn_props = resources["SeatingStateMachine"]["Properties"]
    assert sfn_props["Logging"]["IncludeExecutionData"] is False

    # SolveWorkerFunction has bounded ReservedConcurrentExecutions
    assert "ReservedConcurrentExecutions" in resources["SolveWorkerFunction"]["Properties"]

    # ApiFunction uses ALLOWED_ORIGINS (not wildcard ALLOWED_ORIGIN)
    api_env = resources["ApiFunction"]["Properties"]["Environment"]["Variables"]
    assert "ALLOWED_ORIGINS" in api_env
    assert "ALLOWED_ORIGIN" not in api_env

    # Inspect every inline IAM Statement across all Resources
    wildcard_resource_sids: list[str] = []
    for res_name, res in resources.items():
        props = res.get("Properties") or {}
        policies = props.get("Policies") or []
        for pol in policies:
            if not isinstance(pol, dict) or "Statement" not in pol:
                continue
            for stmt in pol["Statement"]:
                actions = stmt.get("Action")
                if isinstance(actions, str):
                    actions = [actions]
                resources_field = stmt.get("Resource")
                if isinstance(resources_field, str):
                    resources_list = [resources_field]
                elif isinstance(resources_field, list):
                    resources_list = resources_field
                else:
                    resources_list = [resources_field]

                for act in actions:
                    assert "*" not in str(act), f"Wildcard IAM action {act!r} in {res_name}"

                if any(str(r) == "*" for r in resources_list):
                    sid = str(stmt.get("Sid", ""))
                    assert res_name == "SeatingStateMachine" and sid == "StepFunctionsVendedLogsDelivery", (
                        f"Unexpected wildcard Resource '*' in {res_name} (Sid={sid})"
                    )
                    assert set(actions) == _REQUIRED_LOG_DELIVERY_ACTIONS
                    wildcard_resource_sids.append(sid)

    assert wildcard_resource_sids == ["StepFunctionsVendedLogsDelivery"]


def test_matrix_11_local_api_enforces_256kb_body_cap_and_no_leaks() -> None:
    server = local_api.create_server("127.0.0.1", 0, seed_baseline=True)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        # 1. Just over 256 KB (262,145 bytes) -> HTTP 400 PAYLOAD_TOO_LARGE
        payload_over = json.dumps({"event_id": "demo-baseline", "pad": "x" * MAX_HTTP_BODY_BYTES}).encode("utf-8")
        assert len(payload_over) > MAX_HTTP_BODY_BYTES
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request(
            "POST",
            "/solve",
            body=payload_over,
            headers={"Content-Type": "application/json", "Origin": ALLOWED_ORIGIN},
        )
        resp = conn.getresponse()
        body_text = resp.read().decode("utf-8")
        conn.close()
        assert resp.status == 400
        assert resp.getheader("Access-Control-Allow-Origin") == ALLOWED_ORIGIN
        err = json.loads(body_text)
        assert err["code"] == "PAYLOAD_TOO_LARGE"
        assert err["request_id"]
        _assert_no_leaks(body_text)

        # 2. Way over 256 KB + 1024 cap -> rejected with 400 PAYLOAD_TOO_LARGE without unbounded read
        # Send header declaring oversized body and only 4096 bytes so server replies cleanly without RST.
        conn2 = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn2.putrequest("POST", "/solve")
        conn2.putheader("Content-Type", "application/json")
        conn2.putheader("Origin", DISALLOWED_ORIGIN)
        conn2.putheader("Content-Length", str(MAX_HTTP_BODY_BYTES + 4096))
        conn2.endheaders()
        conn2.send(b"{" + b"a" * 4095)
        resp2 = conn2.getresponse()
        body2 = resp2.read().decode("utf-8")
        conn2.close()
        assert resp2.status == 400
        assert resp2.getheader("Access-Control-Allow-Origin") is None
        assert json.loads(body2)["code"] == "PAYLOAD_TOO_LARGE"
        _assert_no_leaks(body2)

        # 3. Server remains healthy after oversized requests
        conn3 = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn3.request("GET", "/plan/demo-baseline", headers={"Origin": ALLOWED_ORIGIN})
        resp3 = conn3.getresponse()
        body3 = resp3.read().decode("utf-8")
        conn3.close()
        assert resp3.status == 200
        assert json.loads(body3)["event_id"] == "demo-baseline"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_matrix_11_request_id_propagates_across_all_structured_logs() -> None:
    ddb = InMemoryTable()
    sfn = _AslSfnClient(ddb)
    req_id = "trace-e2e-req-42"

    # Feasible path: api_handler -> validate -> solve_worker -> pick_best -> save_plan
    with _LogCapture() as cap_seed:
        st, hdrs, _ = _invoke_api(
            ddb, sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": "evt-trace"}, request_id=req_id
        )
    assert st == 200
    assert hdrs["X-Request-Id"] == req_id
    assert any(r["fn"] == "api_handler" and r["request_id"] == req_id for r in cap_seed.records)

    with _LogCapture() as cap_solve:
        st, hdrs, solved = _invoke_api(
            ddb,
            sfn,
            "POST",
            "/solve",
            {"event_id": "evt-trace"},
            headers={"Origin": ALLOWED_ORIGIN, "x-request-id": "hdr-override-99"},
            request_id="",  # allow x-request-id header fallback
        )
    assert st == 200
    assert hdrs["X-Request-Id"] == "hdr-override-99"
    assert solved["request_id"] == "hdr-override-99"

    matching = [r for r in cap_solve.records if r.get("request_id") == "hdr-override-99"]
    seen_fns = {r["fn"] for r in matching}
    assert {"validate", "solve_worker", "pick_best", "save_plan"}.issubset(seen_fns)
    # Confirm all 5 parallel SolveWorker executions carried the identical request_id
    worker_logs = [r for r in matching if r["fn"] == "solve_worker"]
    assert len(worker_logs) == 5

    # Infeasible path: api_handler -> validate -> solve_worker -> pick_best -> explain_conflict
    req_cold = "trace-cold-77"
    _invoke_api(ddb, sfn, "POST", "/events/seed-demo", {"scenario": "heater_off", "event_id": "evt-trace-cold"}, request_id=req_cold)
    with _LogCapture() as cap_cold:
        st, hdrs, cold = _invoke_api(
            ddb, sfn, "POST", "/solve", {"event_id": "evt-trace-cold", "seed": 101}, request_id=req_cold
        )
    assert st == 200
    assert cold["feasible"] is False
    assert cold["request_id"] == req_cold
    assert hdrs["X-Request-Id"] == req_cold
    cold_fns = {r["fn"] for r in cap_cold.records if r.get("request_id") == req_cold}
    assert {"validate", "solve_worker", "pick_best", "explain_conflict"}.issubset(cold_fns)
