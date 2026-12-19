"""API Gateway HTTP API v2 Lambda handler for Shaadi Seating Solver.

Routes:
  - OPTIONS *               -> CORS preflight
  - GET  /health            -> Lightweight health check / EventBridge warmer target (no DDB)
  - POST /events            -> Create a custom wedding event with unguessable event_id
  - POST /events/seed-demo  -> Seed baseline or heater_off demo into DynamoDB (idempotent)
  - POST /solve             -> Start Express Step Functions solve workflow
  - POST /repair            -> Start Express Step Functions repair workflow
  - GET  /plan/{eventId}    -> Read event metadata, warmth grid, guests, tables, and plan

Supports table and sfn_client dependency injection for local_api.py and tests.
Pure Python stdlib at import time; boto3 imported lazily only in AWS runtime.
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
import uuid
from typing import Any
from urllib.parse import unquote

from lambdas.common import (
    APP_VERSION,
    ApiError,
    BadRequestError,
    ConflictError,
    DEFAULT_REGION,
    EVENT_META_SK,
    MAX_GUESTS_PER_EVENT,
    MAX_HTTP_BODY_BYTES,
    NotFoundError,
    ThrottledError,
    aws_error_code,
    build_aws_meta,
    build_default_tables,
    build_default_venue,
    canonical_seed_hash,
    cap_budget_sec,
    delete_prefix,
    extract_origin,
    generate_event_id,
    get_data_dir,
    get_dynamodb_table,
    get_sfn_client,
    guest_sk,
    http_response,
    is_conditional_check_failed,
    is_throttling_error,
    json_byte_size,
    load_event_bundle,
    load_plan_version,
    log_json,
    merge_and_sort_guests,
    normalize_timings,
    parse_venue_tables_config,
    query_prefix,
    table_sk,
    to_ddb,
    utc_now_iso,
    validate_event_rules,
)
from solver.config import SolverConfig
from solver.models import Guest, RepairRequest, Table, Venue
from solver.warmth import compute_table_warmth, compute_warmth_grid

_PLAN_PATH_RE = re.compile(r"^/plan/([^/]+)$")
_EXEC_NAME_BAD_RE = re.compile(r"[^A-Za-z0-9_-]+")
_REQ_ID_SAFE_RE = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")
_SCENARIO_FILES = {
    "baseline": "demo_baseline.json",
    "heater_off": "demo_heater_off.json",
}
_THROTTLE_CODES = frozenset({
    "Throttling",
    "ThrottlingException",
    "TooManyRequestsException",
    "ProvisionedThroughputExceededException",
    "RequestLimitExceeded",
    "THROTTLED",
})


def _extract_method_and_path(event: dict[str, Any]) -> tuple[str, str]:
    req_ctx = event.get("requestContext") or {}
    http_ctx = req_ctx.get("http") or {}
    method = str(http_ctx.get("method") or event.get("httpMethod") or "GET").upper()
    raw_path = str(event.get("rawPath") or event.get("path") or "/")
    if len(raw_path) > 1 and raw_path.endswith("/"):
        raw_path = raw_path.rstrip("/")
    return method, raw_path


def _extract_request_id(event: dict[str, Any], context: Any) -> str:
    ctx_id = getattr(context, "aws_request_id", None)
    if ctx_id and _REQ_ID_SAFE_RE.match(str(ctx_id)):
        return str(ctx_id)
    req_ctx = event.get("requestContext") or {}
    gw_id = req_ctx.get("requestId")
    if gw_id and _REQ_ID_SAFE_RE.match(str(gw_id)):
        return str(gw_id)
    headers = event.get("headers") or {}
    if isinstance(headers, dict):
        for k, v in headers.items():
            if str(k).lower() == "x-request-id" and isinstance(v, str) and _REQ_ID_SAFE_RE.match(v.strip()):
                return v.strip()
    return uuid.uuid4().hex[:12]


def _reject_non_finite_json(value: str) -> Any:
    raise BadRequestError(f"Non-finite JSON number {value!r} is not allowed")


def _parse_json_body(event: dict[str, Any], *, allow_empty: bool = False) -> dict[str, Any]:
    raw = event.get("body")
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        if allow_empty:
            return {}
        raise BadRequestError("Request body must be non-empty JSON")
    if isinstance(raw, dict):
        if json_byte_size(raw) > MAX_HTTP_BODY_BYTES:
            raise BadRequestError("Request body exceeds 256 KB limit", code="PAYLOAD_TOO_LARGE")
        return raw
    if not isinstance(raw, str):
        raise BadRequestError("Request body must be a JSON string")
    if len(raw.encode("utf-8")) > MAX_HTTP_BODY_BYTES:
        raise BadRequestError("Request body exceeds 256 KB limit", code="PAYLOAD_TOO_LARGE")
    if event.get("isBase64Encoded"):
        try:
            decoded_bytes = base64.b64decode(raw)
        except Exception as exc:
            raise BadRequestError("Invalid base64 request body") from exc
        if len(decoded_bytes) > MAX_HTTP_BODY_BYTES:
            raise BadRequestError("Request body exceeds 256 KB limit", code="PAYLOAD_TOO_LARGE")
        try:
            raw = decoded_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise BadRequestError("Request body must be valid UTF-8") from exc
    try:
        parsed = json.loads(raw, parse_constant=_reject_non_finite_json)
    except json.JSONDecodeError as exc:
        raise BadRequestError(f"Invalid JSON body: {exc.msg}") from exc
    if not isinstance(parsed, dict):
        raise BadRequestError("JSON body must be an object")
    return parsed


def _make_execution_name(mode: str, event_id: str) -> str:
    clean = _EXEC_NAME_BAD_RE.sub("-", event_id).strip("-") or "event"
    prefix = f"{mode}-{clean[:40]}-{uuid.uuid4().hex[:12]}"
    return prefix[:80]


def _extract_event_id_from_path(event: dict[str, Any], path: str) -> str | None:
    path_params = event.get("pathParameters") or {}
    if isinstance(path_params, dict) and path_params.get("eventId"):
        return unquote(str(path_params["eventId"])).strip()
    m = _PLAN_PATH_RE.match(path)
    if m:
        return unquote(m.group(1)).strip()
    return None


def _handle_create_event(
    body: dict[str, Any],
    ddb: Any,
    request_id: str,
) -> dict[str, Any]:
    raw_name = body.get("name")
    if not isinstance(raw_name, str) or not raw_name.strip():
        raise BadRequestError("Field 'name' must be a non-empty string")
    name = raw_name.strip()
    if len(name) > 160:
        raise BadRequestError("Field 'name' must be <= 160 characters")

    if "guests" not in body or not isinstance(body["guests"], list):
        raise BadRequestError("Field 'guests' must be a list of guest objects")
    raw_guests = body["guests"]
    if len(raw_guests) > MAX_GUESTS_PER_EVENT:
        raise BadRequestError(
            f"Guest count ({len(raw_guests)}) exceeds maximum allowed ({MAX_GUESTS_PER_EVENT})"
        )

    raw_late = body.get("late_rsvp_demo")
    if raw_late is None:
        raw_late_list: list[Any] = []
    elif isinstance(raw_late, list):
        if len(raw_late) > MAX_GUESTS_PER_EVENT:
            raise BadRequestError(
                f"late_rsvp_demo count ({len(raw_late)}) exceeds maximum allowed ({MAX_GUESTS_PER_EVENT})"
            )
        raw_late_list = raw_late
    else:
        raise BadRequestError("Field 'late_rsvp_demo' must be a list of guest objects")

    config = SolverConfig()
    try:
        guests: list[Guest] = []
        for g in raw_guests:
            if not isinstance(g, dict):
                raise ValueError("Each guest must be an object")
            guests.append(Guest.from_dict(g))

        late_rsvp_demo: list[dict[str, Any]] = []
        for g in raw_late_list:
            if not isinstance(g, dict):
                raise ValueError("Each late_rsvp_demo entry must be an object")
            late_rsvp_demo.append(Guest.from_dict(g).to_dict())

        raw_venue = body.get("venue")
        if raw_venue is None:
            venue = build_default_venue(config)
        elif isinstance(raw_venue, dict):
            venue = Venue.from_dict(raw_venue)
        else:
            raise ValueError("Field 'venue' must be an object")

        raw_tables = body.get("tables")
        if raw_tables is None:
            tables = build_default_tables(guests, venue, config)
        elif isinstance(raw_tables, list):
            if not raw_tables:
                raise ValueError("Field 'tables' must be a non-empty list when provided")
            tables = []
            for t in raw_tables:
                if not isinstance(t, dict):
                    raise ValueError("Each table must be an object")
                tables.append(Table.from_dict(t))
        else:
            raise ValueError("Field 'tables' must be a list of table objects")
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc

    tables.sort(key=lambda t: t.id)
    warmed_tables = compute_table_warmth(tables, venue, config)
    guests.sort(key=lambda g: g.id)
    validate_event_rules(venue, warmed_tables, guests)

    warmth_grid = compute_warmth_grid(venue, nx=24, ny=18, config=config)
    tables_dicts = [t.to_dict() for t in warmed_tables]
    guests_dicts = [g.to_dict() for g in guests]
    now_iso = utc_now_iso()

    # Server always assigns an unguessable event_id (ignore any client-supplied value).
    event_id = ""
    share_path = ""
    for attempt in range(3):
        candidate_id = generate_event_id()
        candidate_share = f"/?event={candidate_id}"
        meta_item: dict[str, Any] = {
            "PK": candidate_id,
            "SK": EVENT_META_SK,
            "event_id": candidate_id,
            "name": name,
            "scenario": "custom",
            "venue": venue.to_dict(),
            "config": config.to_dict(),
            "latest_version": None,
            "updated_at": now_iso,
            "late_rsvp_demo": late_rsvp_demo,
            "warmth_grid": warmth_grid,
            "conflict_latest": None,
            "share_path": candidate_share,
        }
        try:
            ddb.put_item(
                Item=to_ddb(meta_item),
                ConditionExpression="attribute_not_exists(PK) AND attribute_not_exists(SK)",
            )
            event_id = candidate_id
            share_path = candidate_share
            break
        except Exception as exc:
            if not is_conditional_check_failed(exc) or attempt == 2:
                raise

    with ddb.batch_writer() as writer:
        for td in tables_dicts:
            item = dict(td)
            item["PK"] = event_id
            item["SK"] = table_sk(td["id"])
            writer.put_item(Item=to_ddb(item))
        for gd in guests_dicts:
            item = dict(gd)
            item["PK"] = event_id
            item["SK"] = guest_sk(gd["id"])
            writer.put_item(Item=to_ddb(item))

    log_json(
        "INFO",
        "Created custom event",
        request_id=request_id,
        event_id=event_id,
        fn="api_handler",
        extra={
            "scenario": "custom",
            "tables": len(tables_dicts),
            "guests": len(guests_dicts),
            "late_rsvp_demo": len(late_rsvp_demo),
        },
    )
    return {
        "event_id": event_id,
        "name": name,
        "scenario": "custom",
        "venue": venue.to_dict(),
        "tables": tables_dicts,
        "guests": guests_dicts,
        "warmth_grid": warmth_grid,
        "late_rsvp_demo": late_rsvp_demo,
        "latest_version": None,
        "share_path": share_path,
        "request_id": request_id,
    }


def _handle_seed_demo(
    body: dict[str, Any],
    ddb: Any,
    request_id: str,
) -> dict[str, Any]:
    raw_scenario = body.get("scenario", "baseline")
    if not isinstance(raw_scenario, str):
        raise BadRequestError("Field 'scenario' must be a string")
    scenario = raw_scenario.strip().lower()
    if scenario not in _SCENARIO_FILES:
        raise BadRequestError(
            f"Invalid scenario '{scenario}'; expected 'baseline' or 'heater_off'"
        )

    data_path = get_data_dir() / _SCENARIO_FILES[scenario]
    with data_path.open("r", encoding="utf-8") as fh:
        raw_demo = json.load(fh)

    raw_event_id = body.get("event_id")
    if raw_event_id is None:
        event_id = str(raw_demo["event_id"])
    else:
        if not isinstance(raw_event_id, str) or not raw_event_id.strip():
            raise BadRequestError("Field 'event_id' must be a non-empty string")
        event_id = raw_event_id.strip()
        if len(event_id) > 128 or "/" in event_id:
            raise BadRequestError("Field 'event_id' must be <= 128 chars and contain no '/'")

    try:
        venue = Venue.from_dict(raw_demo["venue"])
        config = SolverConfig.from_dict(raw_demo.get("config") or {})
        tables = [Table.from_dict(t) for t in raw_demo["tables"]]
        guests = [Guest.from_dict(g) for g in raw_demo["guests"]]
        late_rsvp_demo = [Guest.from_dict(g).to_dict() for g in raw_demo.get("late_rsvp_demo", [])]
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc

    tables.sort(key=lambda t: t.id)
    warmed_tables = compute_table_warmth(tables, venue, config)
    guests.sort(key=lambda g: g.id)
    validate_event_rules(venue, warmed_tables, guests)

    warmth_grid = compute_warmth_grid(venue, nx=24, ny=18, config=config)
    name = str(raw_demo.get("name", f"Shaadi Seating ({scenario})"))
    tables_dicts = [t.to_dict() for t in warmed_tables]
    guests_dicts = [g.to_dict() for g in guests]
    seed_hash = canonical_seed_hash(
        {
            "scenario": scenario,
            "name": name,
            "venue": venue.to_dict(),
            "tables": tables_dicts,
            "guests": guests_dicts,
            "late_rsvp_demo": late_rsvp_demo,
            "config": config.to_dict(),
        }
    )

    # Idempotent fast path: if unchanged fresh demo already exists, skip rewriting.
    existing_meta = ddb.get_item(Key={"PK": event_id, "SK": EVENT_META_SK}).get("Item")
    if (
        existing_meta
        and existing_meta.get("seed_hash") == seed_hash
        and existing_meta.get("latest_version") is None
        and existing_meta.get("conflict_latest") is None
        and len(query_prefix(ddb, event_id, "guest#")) == len(guests_dicts)
    ):
        log_json(
            "INFO",
            "Seeded demo event (idempotent hit)",
            request_id=request_id,
            event_id=event_id,
            fn="api_handler",
            extra={"scenario": scenario, "seed_hash": seed_hash[:12]},
        )
        return {
            "event_id": event_id,
            "name": name,
            "scenario": scenario,
            "venue": venue.to_dict(),
            "tables": tables_dicts,
            "guests": guests_dicts,
            "warmth_grid": warmth_grid,
            "late_rsvp_demo": late_rsvp_demo,
            "latest_version": None,
        }

    now_iso = utc_now_iso()
    # Clear prior state for this event_id so re-seeding resets cleanly.
    delete_prefix(ddb, event_id, "table#")
    delete_prefix(ddb, event_id, "guest#")
    delete_prefix(ddb, event_id, "plan#")

    meta_item: dict[str, Any] = {
        "PK": event_id,
        "SK": EVENT_META_SK,
        "event_id": event_id,
        "name": name,
        "scenario": scenario,
        "venue": venue.to_dict(),
        "config": config.to_dict(),
        "latest_version": None,
        "updated_at": now_iso,
        "late_rsvp_demo": late_rsvp_demo,
        "warmth_grid": warmth_grid,
        "conflict_latest": None,
        "seed_hash": seed_hash,
    }
    ddb.put_item(Item=to_ddb(meta_item))

    with ddb.batch_writer() as writer:
        for td in tables_dicts:
            item = dict(td)
            item["PK"] = event_id
            item["SK"] = table_sk(td["id"])
            writer.put_item(Item=to_ddb(item))
        for gd in guests_dicts:
            item = dict(gd)
            item["PK"] = event_id
            item["SK"] = guest_sk(gd["id"])
            writer.put_item(Item=to_ddb(item))

    log_json(
        "INFO",
        "Seeded demo event",
        request_id=request_id,
        event_id=event_id,
        fn="api_handler",
        extra={
            "scenario": scenario,
            "tables": len(tables_dicts),
            "guests": len(guests_dicts),
            "late_rsvp_demo": len(late_rsvp_demo),
            "seed_hash": seed_hash[:12],
        },
    )
    return {
        "event_id": event_id,
        "name": name,
        "scenario": scenario,
        "venue": venue.to_dict(),
        "tables": tables_dicts,
        "guests": guests_dicts,
        "warmth_grid": warmth_grid,
        "late_rsvp_demo": late_rsvp_demo,
        "latest_version": None,
    }


def _invoke_state_machine(
    sfn: Any,
    state_machine_arn: str,
    mode: str,
    event_id: str,
    payload: dict[str, Any],
    request_id: str,
) -> tuple[dict[str, Any], str | None]:
    input_str = json.dumps(payload, separators=(",", ":"))
    if len(input_str.encode("utf-8")) > 250_000:
        raise BadRequestError("Workflow input payload exceeds Express Step Functions limit", code="PAYLOAD_TOO_LARGE")

    exec_name = _make_execution_name(mode, event_id)
    resp = sfn.start_sync_execution(
        stateMachineArn=state_machine_arn,
        name=exec_name,
        input=input_str,
    )
    exec_arn = resp.get("executionArn")
    status = resp.get("status")
    if status != "SUCCEEDED":
        err_code = str(resp.get("error") or "WORKFLOW_FAILED")
        cause = str(resp.get("cause") or "Step Functions execution did not succeed")
        log_json(
            "ERROR",
            "Step Functions execution failed",
            request_id=request_id,
            event_id=event_id,
            fn="api_handler",
            extra={"mode": mode, "status": status, "error": err_code, "cause": cause[:400]},
        )
        if err_code in _THROTTLE_CODES:
            raise ThrottledError()
        if err_code == "VERSION_CONFLICT":
            raise ConflictError("Concurrent plan save conflict; please retry")
        if err_code == "BAD_REQUEST":
            raise BadRequestError(cause[:300])
        if err_code == "NOT_FOUND":
            raise NotFoundError(cause[:300])
        raise ApiError(500, "WORKFLOW_FAILED", "Seating workflow failed; please retry")

    raw_output = resp.get("output") or "{}"
    try:
        output = json.loads(raw_output) if isinstance(raw_output, str) else dict(raw_output)
    except json.JSONDecodeError as exc:
        raise ApiError(500, "INVALID_WORKFLOW_OUTPUT", "Malformed Step Functions output") from exc
    return output, exec_arn


def _handle_solve(
    body: dict[str, Any],
    ddb: Any,
    sfn: Any,
    state_machine_arn: str,
    request_id: str,
) -> dict[str, Any]:
    req_t0 = time.perf_counter()
    event_id = body.get("event_id")
    if not isinstance(event_id, str) or not event_id.strip():
        raise BadRequestError("Field 'event_id' must be a non-empty string")
    event_id = event_id.strip()

    bundle = load_event_bundle(ddb, event_id)
    venue, tables, config = parse_venue_tables_config(bundle)
    guests = [Guest.from_dict(g) for g in bundle["guests"]]
    known_guest_ids = {g.id for g in guests}

    raw_frozen = body.get("frozen_ids")
    frozen_ids: list[str] | None = None
    if raw_frozen is not None:
        if not isinstance(raw_frozen, list) or not all(isinstance(x, str) and x.strip() for x in raw_frozen):
            raise BadRequestError("Field 'frozen_ids' must be a list of non-empty guest ID strings")
        deduped: list[str] = []
        for fid in raw_frozen:
            clean_fid = fid.strip()
            if clean_fid not in known_guest_ids:
                raise BadRequestError(f"Unknown guest ID '{clean_fid}' in frozen_ids")
            if clean_fid not in deduped:
                deduped.append(clean_fid)
        frozen_ids = deduped

    raw_ca = body.get("current_assignment")
    current_assignment: dict[str, str] | None = None
    if raw_ca is not None:
        if not isinstance(raw_ca, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in raw_ca.items()
        ):
            raise BadRequestError("Field 'current_assignment' must map string guest IDs to string table IDs")
        current_assignment = dict(raw_ca)

    validate_event_rules(venue, tables, guests, current_assignment=current_assignment)
    budget_sec = cap_budget_sec(body.get("solve_budget_sec"), config)

    seed = body.get("seed")
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise BadRequestError("Field 'seed' must be an integer or null")

    sfn_input: dict[str, Any] = {
        "mode": "solve",
        "event_id": event_id,
        "request_id": request_id,
        "solve_budget_sec": budget_sec,
    }
    if seed is not None:
        sfn_input["seed"] = seed
    if frozen_ids is not None:
        sfn_input["frozen_ids"] = frozen_ids
    if current_assignment is not None:
        sfn_input["current_assignment"] = current_assignment

    sfn_out, exec_arn = _invoke_state_machine(
        sfn, state_machine_arn, "solve", event_id, sfn_input, request_id
    )

    feasible = bool(sfn_out.get("feasible", False))
    elapsed_sec = float(sfn_out.get("elapsed_sec", 0.0))
    best_flavor = sfn_out.get("best_flavor")
    req_ms = round((time.perf_counter() - req_t0) * 1000.0, 2)
    aws_meta = build_aws_meta(execution_arn=exec_arn, state_machine_arn=state_machine_arn)

    if feasible and sfn_out.get("version") is not None:
        version = int(sfn_out["version"])
        plan_bundle = load_plan_version(ddb, event_id, version)
        raw_timings = sfn_out.get("timings") or plan_bundle["meta"].get("timings")
        timings = normalize_timings(
            raw_timings,
            total_ms=max(
                float(raw_timings.get("total_ms", 0.0)) if isinstance(raw_timings, dict) else 0.0,
                round(elapsed_sec * 1000.0, 2),
                req_ms,
            ),
        )
        return {
            "event_id": event_id,
            "version": version,
            "mode": "solve",
            "feasible": True,
            "best_flavor": best_flavor or plan_bundle["meta"].get("best_flavor"),
            "plans": plan_bundle["plans"],
            "diff": None,
            "conflict": None,
            "elapsed_sec": elapsed_sec,
            "execution_arn": exec_arn,
            "timings": timings,
            "aws_meta": aws_meta,
            "request_id": request_id,
        }

    raw_timings = sfn_out.get("timings")
    timings = normalize_timings(
        raw_timings,
        total_ms=max(
            float(raw_timings.get("total_ms", 0.0)) if isinstance(raw_timings, dict) else 0.0,
            round(elapsed_sec * 1000.0, 2),
            req_ms,
        ),
    )
    return {
        "event_id": event_id,
        "version": None,
        "mode": "solve",
        "feasible": False,
        "best_flavor": best_flavor,
        "plans": {},
        "diff": None,
        "conflict": sfn_out.get("conflict"),
        "elapsed_sec": elapsed_sec,
        "execution_arn": exec_arn,
        "timings": timings,
        "aws_meta": aws_meta,
        "request_id": request_id,
    }


def _handle_repair(
    body: dict[str, Any],
    ddb: Any,
    sfn: Any,
    state_machine_arn: str,
    request_id: str,
) -> dict[str, Any]:
    req_t0 = time.perf_counter()
    raw_new = body.get("new_guests")
    if isinstance(raw_new, list) and len(raw_new) > MAX_GUESTS_PER_EVENT:
        raise BadRequestError(
            f"new_guests count ({len(raw_new)}) exceeds maximum allowed ({MAX_GUESTS_PER_EVENT})"
        )

    try:
        req = RepairRequest.from_dict(body)
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc

    event_id = req.event_id.strip()
    if not event_id:
        raise BadRequestError("Field 'event_id' must be a non-empty string")

    bundle = load_event_bundle(ddb, event_id)
    meta = bundle["meta"]
    venue, tables, config = parse_venue_tables_config(bundle)
    budget_sec = cap_budget_sec(req.solve_budget_sec, config)

    # Fail fast with 400/404 before invoking Step Functions.
    if not req.current_assignment or req.base_version is not None:
        target_version = req.base_version if req.base_version is not None else meta.get("latest_version")
        if target_version is None:
            raise BadRequestError(
                f"Event '{event_id}' has no solved base plan yet; run POST /solve first"
            )
        base_bundle = load_plan_version(ddb, event_id, int(target_version))
        if req.base_flavor not in base_bundle["plans"]:
            raise NotFoundError(
                f"Base flavor '{req.base_flavor}' not found in version {target_version}"
            )
        resolved_base_version: int | None = int(target_version)
        resolved_ca = dict(base_bundle["plans"][req.base_flavor]["assignment"])
    else:
        resolved_base_version = None
        resolved_ca = dict(req.current_assignment)

    existing_ids = {str(g["id"]) for g in bundle["guests"]}
    seen_new: set[str] = set()
    for ng in req.new_guests:
        if ng.id in seen_new:
            raise BadRequestError(f"Duplicate guest ID in new_guests: '{ng.id}'")
        if ng.id in existing_ids:
            raise BadRequestError(f"New guest ID '{ng.id}' already exists in event '{event_id}'")
        seen_new.add(ng.id)

    merged_guests, _ = merge_and_sort_guests(
        bundle["guests"],
        [g.to_dict() for g in req.new_guests],
        frozen_ids=list(req.frozen_ids),
    )
    validate_event_rules(
        venue,
        tables,
        merged_guests,
        current_assignment=resolved_ca,
    )

    sfn_input: dict[str, Any] = {
        "mode": "repair",
        "event_id": event_id,
        "request_id": request_id,
        "base_version": resolved_base_version,
        "base_flavor": req.base_flavor,
        "current_assignment": req.current_assignment,
        "new_guests": [g.to_dict() for g in req.new_guests],
        "frozen_ids": list(req.frozen_ids),
        "move_penalty": req.move_penalty,
        "solve_budget_sec": budget_sec,
    }
    if req.seed is not None:
        sfn_input["seed"] = req.seed

    if json_byte_size(sfn_input) > 250_000:
        raise BadRequestError("Repair payload too large for Express Step Functions", code="PAYLOAD_TOO_LARGE")

    sfn_out, exec_arn = _invoke_state_machine(
        sfn, state_machine_arn, "repair", event_id, sfn_input, request_id
    )

    feasible = bool(sfn_out.get("feasible", False))
    elapsed_sec = float(sfn_out.get("elapsed_sec", 0.0))
    best_flavor = sfn_out.get("best_flavor")
    req_ms = round((time.perf_counter() - req_t0) * 1000.0, 2)
    aws_meta = build_aws_meta(execution_arn=exec_arn, state_machine_arn=state_machine_arn)

    if feasible and sfn_out.get("version") is not None:
        version = int(sfn_out["version"])
        plan_bundle = load_plan_version(ddb, event_id, version)
        raw_timings = sfn_out.get("timings") or plan_bundle["meta"].get("timings")
        timings = normalize_timings(
            raw_timings,
            total_ms=max(
                float(raw_timings.get("total_ms", 0.0)) if isinstance(raw_timings, dict) else 0.0,
                round(elapsed_sec * 1000.0, 2),
                req_ms,
            ),
        )
        return {
            "event_id": event_id,
            "version": version,
            "mode": "repair",
            "feasible": True,
            "best_flavor": best_flavor or plan_bundle["meta"].get("best_flavor"),
            "plans": plan_bundle["plans"],
            "diff": plan_bundle["meta"].get("diff"),
            "conflict": None,
            "elapsed_sec": elapsed_sec,
            "execution_arn": exec_arn,
            "timings": timings,
            "aws_meta": aws_meta,
            "request_id": request_id,
        }

    raw_timings = sfn_out.get("timings")
    timings = normalize_timings(
        raw_timings,
        total_ms=max(
            float(raw_timings.get("total_ms", 0.0)) if isinstance(raw_timings, dict) else 0.0,
            round(elapsed_sec * 1000.0, 2),
            req_ms,
        ),
    )
    return {
        "event_id": event_id,
        "version": None,
        "mode": "repair",
        "feasible": False,
        "best_flavor": best_flavor,
        "plans": {},
        "diff": None,
        "conflict": sfn_out.get("conflict"),
        "elapsed_sec": elapsed_sec,
        "execution_arn": exec_arn,
        "timings": timings,
        "aws_meta": aws_meta,
        "request_id": request_id,
    }


def _handle_get_plan(
    event_id: str,
    query_params: dict[str, Any],
    ddb: Any,
    request_id: str,
) -> dict[str, Any]:
    if not event_id:
        raise BadRequestError("Missing eventId path parameter")
    bundle = load_event_bundle(ddb, event_id)
    meta = bundle["meta"]
    latest_version = meta.get("latest_version")

    raw_version = query_params.get("version")
    requested_version: int | None = None
    if raw_version is not None and str(raw_version).strip() != "":
        try:
            requested_version = int(str(raw_version).strip())
        except ValueError as exc:
            raise BadRequestError("Query parameter 'version' must be a positive integer") from exc
        if requested_version < 1:
            raise BadRequestError("Query parameter 'version' must be >= 1")

    version_out: int | None = None
    feasible: bool | None = None
    best_flavor: str | None = None
    plans: dict[str, Any] = {}
    diff: dict[str, Any] | None = None
    conflict: dict[str, Any] | None = meta.get("conflict_latest")
    timings: dict[str, Any] | None = None
    aws_meta: dict[str, Any] | None = None

    target_v = requested_version if requested_version is not None else (
        int(latest_version) if latest_version is not None else None
    )
    if target_v is not None:
        plan_bundle = load_plan_version(ddb, event_id, target_v)
        pmeta = plan_bundle["meta"]
        version_out = int(pmeta.get("version", target_v))
        feasible = bool(pmeta.get("feasible", False))
        best_flavor = pmeta.get("best_flavor")
        plans = plan_bundle["plans"]
        diff = pmeta.get("diff")
        conflict = pmeta.get("conflict")
        raw_t = pmeta.get("timings")
        if isinstance(raw_t, dict):
            timings = normalize_timings(raw_t)
        raw_aws = pmeta.get("aws_meta")
        if isinstance(raw_aws, dict):
            aws_meta = raw_aws
    elif conflict is not None:
        feasible = False
        raw_t = meta.get("timings_latest")
        if isinstance(raw_t, dict):
            timings = normalize_timings(raw_t)
        raw_aws = meta.get("aws_meta_latest")
        if isinstance(raw_aws, dict):
            aws_meta = raw_aws

    log_json(
        "INFO",
        "Loaded event plan",
        request_id=request_id,
        event_id=event_id,
        fn="api_handler",
        extra={"version": version_out, "latest_version": latest_version, "feasible": feasible},
    )
    return {
        "event_id": event_id,
        "name": meta.get("name"),
        "scenario": meta.get("scenario"),
        "venue": meta.get("venue"),
        "tables": bundle["tables"],
        "guests": bundle["guests"],
        "warmth_grid": meta.get("warmth_grid"),
        "late_rsvp_demo": meta.get("late_rsvp_demo", []),
        "version": version_out,
        "latest_version": latest_version,
        "feasible": feasible,
        "best_flavor": best_flavor,
        "plans": plans,
        "diff": diff,
        "conflict": conflict,
        "timings": timings,
        "aws_meta": aws_meta,
        "updated_at": meta.get("updated_at"),
        "request_id": request_id,
    }


def _handle_health(event: dict[str, Any], request_id: str) -> dict[str, Any]:
    warmer = event.get("source") == "eventbridge.warmer"
    region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or DEFAULT_REGION
    return {
        "status": "ok",
        "region": region,
        "version": APP_VERSION,
        "warmer": warmer,
        "request_id": request_id,
        "timestamp": utc_now_iso(),
    }


def handler(
    event: dict[str, Any],
    context: Any = None,
    *,
    table: Any = None,
    sfn_client: Any = None,
    state_machine_arn: str | None = None,
) -> dict[str, Any]:
    """HTTP API v2 Lambda entrypoint with strict CORS allowlist and safe errors."""
    request_id = _extract_request_id(event, context)
    origin = extract_origin(event)
    method, path = _extract_method_and_path(event)

    if method == "OPTIONS":
        return http_response(200, {}, request_origin=origin, request_id=request_id)

    # Zero-DynamoDB fast path for GET /health and EventBridge Scheduler warmer pings.
    if (method == "GET" and path == "/health") or event.get("source") == "eventbridge.warmer":
        return http_response(
            200,
            _handle_health(event, request_id),
            request_origin=origin,
            request_id=request_id,
        )

    try:
        ddb = table if table is not None else get_dynamodb_table()

        if method == "POST" and path == "/events":
            body = _parse_json_body(event)
            data = _handle_create_event(body, ddb, request_id)
            return http_response(200, data, request_origin=origin, request_id=request_id)

        if method == "POST" and path == "/events/seed-demo":
            body = _parse_json_body(event, allow_empty=True)
            data = _handle_seed_demo(body, ddb, request_id)
            return http_response(200, data, request_origin=origin, request_id=request_id)

        if method == "POST" and path == "/solve":
            body = _parse_json_body(event)
            sfn = sfn_client if sfn_client is not None else get_sfn_client()
            arn = state_machine_arn or os.environ.get("STATE_MACHINE_ARN", "")
            if not arn:
                raise ApiError(500, "MISSING_CONFIG", "STATE_MACHINE_ARN is not configured")
            data = _handle_solve(body, ddb, sfn, arn, request_id)
            return http_response(200, data, request_origin=origin, request_id=request_id)

        if method == "POST" and path == "/repair":
            body = _parse_json_body(event)
            sfn = sfn_client if sfn_client is not None else get_sfn_client()
            arn = state_machine_arn or os.environ.get("STATE_MACHINE_ARN", "")
            if not arn:
                raise ApiError(500, "MISSING_CONFIG", "STATE_MACHINE_ARN is not configured")
            data = _handle_repair(body, ddb, sfn, arn, request_id)
            return http_response(200, data, request_origin=origin, request_id=request_id)

        if method == "GET" and path.startswith("/plan/"):
            event_id = _extract_event_id_from_path(event, path)
            if not event_id:
                raise BadRequestError("Missing eventId path parameter")
            query_params = event.get("queryStringParameters") or {}
            data = _handle_get_plan(event_id, query_params, ddb, request_id)
            return http_response(200, data, request_origin=origin, request_id=request_id)

        raise NotFoundError(f"Route not found: {method} {path}")

    except ApiError as exc:
        log_json(
            "WARNING",
            "API request rejected",
            request_id=request_id,
            fn="api_handler",
            extra={"method": method, "path": path, "status": exc.status_code, "code": exc.code},
        )
        return http_response(
            exc.status_code,
            {
                "error": exc.message,
                "code": exc.code,
                "message": exc.message,
                "request_id": request_id,
            },
            request_origin=origin,
            request_id=request_id,
        )
    except Exception as exc:
        if is_throttling_error(exc):
            log_json(
                "WARNING",
                "AWS throttling encountered",
                request_id=request_id,
                fn="api_handler",
                extra={"method": method, "path": path, "code": aws_error_code(exc)},
            )
            return http_response(
                429,
                {
                    "error": "Rate limit exceeded; please retry shortly",
                    "code": "THROTTLED",
                    "message": "Rate limit exceeded; please retry shortly",
                    "request_id": request_id,
                },
                request_origin=origin,
                request_id=request_id,
            )
        if is_conditional_check_failed(exc):
            return http_response(
                409,
                {
                    "error": "Concurrent update conflict; please retry",
                    "code": "VERSION_CONFLICT",
                    "message": "Concurrent update conflict; please retry",
                    "request_id": request_id,
                },
                request_origin=origin,
                request_id=request_id,
            )
        log_json(
            "ERROR",
            "Unhandled API error",
            request_id=request_id,
            fn="api_handler",
            extra={"method": method, "path": path, "exc_type": type(exc).__name__, "detail": str(exc)[:300]},
        )
        return http_response(
            500,
            {
                "error": "Internal server error",
                "code": "INTERNAL_ERROR",
                "message": "Internal server error",
                "request_id": request_id,
            },
            request_origin=origin,
            request_id=request_id,
        )
