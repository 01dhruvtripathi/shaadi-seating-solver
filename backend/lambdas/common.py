"""Shared helpers for Shaadi Seating Solver Lambda handlers and local server.

Pure Python stdlib only at import time. boto3 is imported lazily inside AWS
helper functions so unit tests and local_api.py run with zero AWS dependencies.
Compatible with Python 3.10-3.12.
"""

from __future__ import annotations

import copy
import datetime as _dt
import decimal
import hashlib
import json
import logging
import math
import os
import re
import sys
import threading
from decimal import Decimal
from pathlib import Path
from typing import Any

from solver.config import DEFAULT_CONFIG, SolverConfig
from solver.models import FLAVORS, Guest, Table, Venue

EVENT_META_SK = "event#meta"
MAX_SOLVE_BUDGET_SEC = 9.0
MAX_HTTP_BODY_BYTES = 262_144  # 256 KB
MAX_GUESTS_PER_EVENT = 1000
DEFAULT_ALLOWED_ORIGINS = "http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173"
DEFAULT_SEEDS: list[int] = list(DEFAULT_CONFIG.seeds)
DEFAULT_REGION = "ap-south-1"

_THROTTLE_ERROR_CODES = frozenset({
    "Throttling",
    "ThrottlingException",
    "TooManyRequestsException",
    "ProvisionedThroughputExceededException",
    "RequestLimitExceeded",
})

_SAFE_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
_SECRET_KEY_SUBSTRINGS = ("secret", "token", "password", "credential", "authorization", "key_id")

_logger = logging.getLogger("shaadi_lambdas")
if not _logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(_handler)
    _logger.propagate = False
_init_level = os.environ.get("LOG_LEVEL", "INFO").upper()
_logger.setLevel(_init_level if _init_level in _SAFE_LOG_LEVELS else "INFO")


class ApiError(Exception):
    """Structured HTTP API error."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class BadRequestError(ApiError):
    """HTTP 400 validation or request error."""

    def __init__(self, message: str, code: str = "BAD_REQUEST") -> None:
        super().__init__(400, code, message)


class NotFoundError(ApiError):
    """HTTP 404 resource not found error."""

    def __init__(self, message: str, code: str = "NOT_FOUND") -> None:
        super().__init__(404, code, message)


class ConflictError(ApiError):
    """HTTP 409 conflict error (e.g., concurrent version bump)."""

    def __init__(self, message: str, code: str = "VERSION_CONFLICT") -> None:
        super().__init__(409, code, message)


class ThrottledError(ApiError):
    """HTTP 429 rate-limit / throttling error."""

    def __init__(self, message: str = "Rate limit exceeded; please retry shortly", code: str = "THROTTLED") -> None:
        super().__init__(429, code, message)


class ConditionalCheckFailedException(Exception):
    """boto3 ClientError-compatible exception for InMemoryTable conditions."""

    def __init__(self, message: str = "The conditional request failed") -> None:
        super().__init__(message)
        self.response = {
            "Error": {
                "Code": "ConditionalCheckFailedException",
                "Message": message,
            }
        }


def aws_error_code(exc: BaseException) -> str | None:
    """Extract AWS ClientError code without importing botocore."""
    resp = getattr(exc, "response", None)
    if isinstance(resp, dict):
        err = resp.get("Error")
        if isinstance(err, dict) and err.get("Code"):
            return str(err["Code"])
    name = type(exc).__name__
    if name in _THROTTLE_ERROR_CODES or name == "ConditionalCheckFailedException":
        return name
    return None


def is_conditional_check_failed(exc: BaseException) -> bool:
    """Return True if exc represents DynamoDB ConditionalCheckFailedException."""
    return aws_error_code(exc) == "ConditionalCheckFailedException"


def is_throttling_error(exc: BaseException) -> bool:
    """Return True if exc represents an AWS throttling/rate-limit error."""
    return aws_error_code(exc) in _THROTTLE_ERROR_CODES


def _sanitize_extra(extra: dict[str, Any] | None) -> dict[str, Any]:
    if not extra:
        return {}
    safe: dict[str, Any] = {}
    for k, v in extra.items():
        lk = str(k).lower()
        if any(bad in lk for bad in _SECRET_KEY_SUBSTRINGS):
            safe[str(k)] = "[REDACTED]"
        else:
            safe[str(k)] = v
    return safe


def log_json(
    level: str,
    msg: str,
    *,
    request_id: str | None = None,
    event_id: str | None = None,
    fn: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """Emit a single-line structured JSON log without secrets or env vars."""
    lvl = level.upper()
    if lvl not in _SAFE_LOG_LEVELS:
        lvl = "INFO"
    record: dict[str, Any] = {
        "level": lvl,
        "msg": msg,
        "request_id": request_id,
        "event_id": event_id,
        "fn": fn,
        "extra": _sanitize_extra(extra),
    }
    log_num = getattr(logging, lvl, logging.INFO)
    _logger.log(log_num, json.dumps(record, default=str, separators=(",", ":")))


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format with trailing Z."""
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def table_sk(table_id: str) -> str:
    return f"table#{table_id}"


def guest_sk(guest_id: str) -> str:
    return f"guest#{guest_id}"


def plan_meta_sk(version: int) -> str:
    return f"plan#{version:04d}#meta"


def plan_flavor_sk(version: int, flavor: str) -> str:
    return f"plan#{version:04d}#{flavor}"


def to_ddb(value: Any) -> Any:
    """Recursively convert Python floats to DynamoDB-safe Decimal values."""
    if value is None or isinstance(value, (bool, str, Decimal)):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"Non-finite float cannot be stored in DynamoDB: {value!r}")
        return Decimal(str(value))
    if isinstance(value, list):
        return [to_ddb(v) for v in value]
    if isinstance(value, tuple):
        return [to_ddb(v) for v in value]
    if isinstance(value, dict):
        return {str(k): to_ddb(v) for k, v in value.items()}
    raise TypeError(f"Unsupported DynamoDB value type: {type(value).__name__}")


def from_ddb(value: Any) -> Any:
    """Recursively convert DynamoDB Decimal values back to int or float."""
    if value is None or isinstance(value, (bool, str, int, float)):
        return value
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError(f"Non-finite Decimal read from DynamoDB: {value!r}")
        try:
            if value == value.to_integral_value():
                return int(value)
        except decimal.InvalidOperation:
            pass
        return float(value)
    if isinstance(value, list):
        return [from_ddb(v) for v in value]
    if isinstance(value, dict):
        return {str(k): from_ddb(v) for k, v in value.items()}
    return value


def _parse_key_condition(
    expr: str,
    values: dict[str, Any],
    names: dict[str, str] | None = None,
) -> tuple[str, str | None]:
    """Parse simple DynamoDB PK = :pk [AND begins_with(SK, :prefix)] expressions."""
    def _resolve_attr(token: str) -> str:
        token = token.strip()
        if names and token in names:
            return names[token]
        return token

    parts = re.split(r"\s+AND\s+", expr.strip(), flags=re.IGNORECASE)
    pk_val: str | None = None
    sk_prefix: str | None = None

    for part in parts:
        eq_m = re.fullmatch(r"([#\w]+)\s*=\s*(:\w+)", part.strip())
        if eq_m:
            attr = _resolve_attr(eq_m.group(1))
            val_ref = eq_m.group(2)
            if attr != "PK":
                raise ValueError(f"Unsupported equality key attribute: {attr!r}")
            pk_val = str(values[val_ref])
            continue
        bw_m = re.fullmatch(r"begins_with\(\s*([#\w]+)\s*,\s*(:\w+)\s*\)", part.strip(), flags=re.IGNORECASE)
        if bw_m:
            attr = _resolve_attr(bw_m.group(1))
            val_ref = bw_m.group(2)
            if attr != "SK":
                raise ValueError(f"Unsupported begins_with key attribute: {attr!r}")
            sk_prefix = str(values[val_ref])
            continue
        raise ValueError(f"Unsupported KeyConditionExpression clause: {part!r}")

    if pk_val is None:
        raise ValueError(f"KeyConditionExpression must specify PK: {expr!r}")
    return pk_val, sk_prefix


class _InMemoryBatchWriter:
    def __init__(self, table: "InMemoryTable") -> None:
        self._table = table

    def __enter__(self) -> "_InMemoryBatchWriter":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None

    def put_item(self, Item: dict[str, Any]) -> None:
        self._table.put_item(Item=Item)

    def delete_item(self, Key: dict[str, Any]) -> None:
        self._table.delete_item(Key=Key)


class InMemoryTable:
    """Thread-safe DynamoDB-compatible table storing items via to_ddb/Decimal.

    Implements get_item, put_item, delete_item, query (PK + SK begins_with), and
    batch_writer so local_api.py and unit tests mirror DynamoDB semantics.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._items: dict[tuple[str, str], dict[str, Any]] = {}

    def put_item(
        self,
        Item: dict[str, Any],
        ConditionExpression: str | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        _ = kwargs
        if "PK" not in Item or "SK" not in Item:
            raise ValueError("Item must contain 'PK' and 'SK'")
        stored = to_ddb(Item)
        key = (str(stored["PK"]), str(stored["SK"]))
        with self._lock:
            if ConditionExpression is not None:
                norm = re.sub(r"\s+", " ", ConditionExpression.strip()).lower()
                if norm == "attribute_not_exists(pk) and attribute_not_exists(sk)":
                    if key in self._items:
                        raise ConditionalCheckFailedException()
                elif norm == "attribute_not_exists(pk)":
                    if any(pk == key[0] for pk, _ in self._items):
                        raise ConditionalCheckFailedException()
                elif norm == "attribute_not_exists(sk)":
                    if key in self._items:
                        raise ConditionalCheckFailedException()
                else:
                    raise ValueError(f"Unsupported ConditionExpression: {ConditionExpression!r}")
            self._items[key] = copy.deepcopy(stored)
        return {}

    def get_item(self, Key: dict[str, Any]) -> dict[str, Any]:
        key = (str(Key["PK"]), str(Key["SK"]))
        with self._lock:
            item = self._items.get(key)
            if item is None:
                return {}
            return {"Item": copy.deepcopy(item)}

    def delete_item(self, Key: dict[str, Any]) -> dict[str, Any]:
        key = (str(Key["PK"]), str(Key["SK"]))
        with self._lock:
            self._items.pop(key, None)
        return {}

    def query(
        self,
        KeyConditionExpression: str,
        ExpressionAttributeValues: dict[str, Any],
        ExpressionAttributeNames: dict[str, str] | None = None,
        ScanIndexForward: bool = True,
        ExclusiveStartKey: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        pk_val, sk_prefix = _parse_key_condition(
            KeyConditionExpression,
            ExpressionAttributeValues,
            ExpressionAttributeNames,
        )
        _ = ExclusiveStartKey
        with self._lock:
            matched = [
                copy.deepcopy(item)
                for (pk, sk), item in self._items.items()
                if pk == pk_val and (sk_prefix is None or sk.startswith(sk_prefix))
            ]
        matched.sort(key=lambda it: str(it["SK"]), reverse=not ScanIndexForward)
        return {"Items": matched, "Count": len(matched), "ScannedCount": len(matched)}

    def batch_writer(self) -> _InMemoryBatchWriter:
        return _InMemoryBatchWriter(self)


def query_prefix(table: Any, pk: str, sk_prefix: str) -> list[dict[str, Any]]:
    """Query all items matching PK and SK begins_with(sk_prefix), handling pagination."""
    items: list[dict[str, Any]] = []
    kwargs: dict[str, Any] = {
        "KeyConditionExpression": "PK = :pk AND begins_with(SK, :prefix)",
        "ExpressionAttributeValues": {":pk": pk, ":prefix": sk_prefix},
    }
    while True:
        resp = table.query(**kwargs)
        items.extend(resp.get("Items", []))
        last_key = resp.get("LastEvaluatedKey")
        if not last_key:
            break
        kwargs["ExclusiveStartKey"] = last_key
    return items


def delete_prefix(table: Any, pk: str, sk_prefix: str) -> int:
    """Delete all items matching PK and SK begins_with(sk_prefix)."""
    existing = query_prefix(table, pk, sk_prefix)
    if not existing:
        return 0
    with table.batch_writer() as writer:
        for item in existing:
            writer.delete_item(Key={"PK": item["PK"], "SK": item["SK"]})
    return len(existing)


def get_data_dir() -> Path:
    """Locate data/ directory for both local repo layout and staged dist_src/."""
    here = Path(__file__).resolve()
    candidates = (
        here.parent.parent / "data",       # backend/dist_src/data (Lambda package)
        here.parent.parent.parent / "data",  # <repo>/data (local dev & tests)
    )
    for path in candidates:
        if path.is_dir():
            return path
    raise FileNotFoundError(f"Could not locate data/ directory from {here}")


def get_dynamodb_table(table_name: str | None = None) -> Any:
    """Create a boto3 DynamoDB Table resource (lazy import of boto3)."""
    import boto3  # type: ignore[import-not-found]

    name = table_name or os.environ.get("TABLE_NAME")
    if not name:
        raise RuntimeError("TABLE_NAME environment variable is not set")
    region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or DEFAULT_REGION
    return boto3.resource("dynamodb", region_name=region).Table(name)


def get_sfn_client() -> Any:
    """Create a boto3 Step Functions client (lazy import of boto3)."""
    import boto3  # type: ignore[import-not-found]

    region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or DEFAULT_REGION
    return boto3.client("stepfunctions", region_name=region)


def get_allowed_origins() -> tuple[str, ...]:
    """Return strict CORS origin allowlist (never allows wildcard '*')."""
    raw = os.environ.get("ALLOWED_ORIGINS")
    if raw is None or not raw.strip():
        fallback = os.environ.get("ALLOWED_ORIGIN", "")
        raw = fallback if (fallback.strip() and fallback.strip() != "*") else DEFAULT_ALLOWED_ORIGINS
    out: list[str] = []
    for part in raw.split(","):
        origin = part.strip().rstrip("/")
        if origin and origin != "*" and origin not in out:
            out.append(origin)
    return tuple(out)


def extract_origin(event: dict[str, Any]) -> str | None:
    """Case-insensitively extract the Origin header from an HTTP API v2 event."""
    headers = event.get("headers") or {}
    if not isinstance(headers, dict):
        return None
    for k, v in headers.items():
        if str(k).lower() == "origin" and isinstance(v, str) and v.strip():
            return v.strip().rstrip("/")
    return None


def cors_headers(
    request_origin: str | None = None,
    *,
    request_id: str | None = None,
) -> dict[str, str]:
    """Return strict CORS + JSON headers; never emits Access-Control-Allow-Origin: *."""
    headers: dict[str, str] = {
        "Content-Type": "application/json",
        "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type,X-Request-Id",
        "Vary": "Origin",
    }
    if request_origin:
        norm = request_origin.strip().rstrip("/")
        if norm and norm != "*" and norm in get_allowed_origins():
            headers["Access-Control-Allow-Origin"] = norm
    if request_id:
        headers["X-Request-Id"] = str(request_id)
    return headers


def http_response(
    status_code: int,
    body: dict[str, Any] | None,
    *,
    request_origin: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Build an API Gateway HTTP API v2 response dict."""
    return {
        "statusCode": status_code,
        "headers": cors_headers(request_origin, request_id=request_id),
        "body": json.dumps(body if body is not None else {}, separators=(",", ":")),
        "isBase64Encoded": False,
    }


def canonical_seed_hash(payload: dict[str, Any]) -> str:
    """Compute deterministic SHA-256 hash of demo seed payload for idempotency."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def validate_event_rules(
    venue: Venue,
    tables: list[Table],
    guests: list[Guest],
    *,
    current_assignment: dict[str, str] | None = None,
    max_guests: int = MAX_GUESTS_PER_EVENT,
) -> None:
    """Validate structural invariants shared by api_handler and validate Lambda.

    Raises BadRequestError (HTTP 400) for:
    - Guest count > max_guests (1000)
    - Duplicate guest, table, or fixture IDs
    - Unknown table IDs in current_assignment
    - Self-feuds or feuds referencing unknown guest IDs
    - Families containing minors with zero adult guardians
    """
    if len(guests) > max_guests:
        raise BadRequestError(
            f"Guest count ({len(guests)}) exceeds maximum allowed ({max_guests})"
        )

    fixture_ids: set[str] = set()
    for fx in venue.fixtures:
        if fx.id in fixture_ids:
            raise BadRequestError(f"Duplicate fixture ID: '{fx.id}'")
        fixture_ids.add(fx.id)

    table_ids: set[str] = set()
    for t in tables:
        if t.id in table_ids:
            raise BadRequestError(f"Duplicate table ID: '{t.id}'")
        table_ids.add(t.id)

    guest_ids: set[str] = set()
    for g in guests:
        if g.id in guest_ids:
            raise BadRequestError(f"Duplicate guest ID: '{g.id}'")
        guest_ids.add(g.id)

    for g in guests:
        for fid in g.feud_ids:
            if fid == g.id:
                raise BadRequestError(f"Guest '{g.id}' cannot have a self-feud")
            if fid not in guest_ids:
                raise BadRequestError(
                    f"Guest '{g.id}' references unknown feud guest ID '{fid}'"
                )

    fam_has_minor: set[str] = set()
    fam_has_guardian: set[str] = set()
    for g in guests:
        is_min = g.is_minor or g.age < 18
        if is_min:
            fam_has_minor.add(g.family_id)
        elif g.can_be_guardian:
            fam_has_guardian.add(g.family_id)
    unaccompanied = sorted(fam_has_minor - fam_has_guardian)
    if unaccompanied:
        raise BadRequestError(
            f"Family '{unaccompanied[0]}' has minor guest(s) with zero adult guardians"
        )

    if current_assignment is not None:
        if not isinstance(current_assignment, dict):
            raise BadRequestError("Field 'current_assignment' must be a mapping")
        for gid, tid in current_assignment.items():
            if not isinstance(gid, str) or not isinstance(tid, str):
                raise BadRequestError("current_assignment must map string guest IDs to string table IDs")
            if tid not in table_ids:
                raise BadRequestError(
                    f"Unknown table ID '{tid}' in current_assignment for guest '{gid}'"
                )


def cap_budget_sec(requested: float | int | None, config: SolverConfig) -> float:
    """Validate and cap solve_budget_sec to config.solve_budget_sec and 9.0s."""
    cap = min(float(config.solve_budget_sec), MAX_SOLVE_BUDGET_SEC)
    if requested is None:
        return cap
    if isinstance(requested, bool) or not isinstance(requested, (int, float)):
        raise BadRequestError("Field 'solve_budget_sec' must be a positive number")
    val = float(requested)
    if not math.isfinite(val) or val <= 0:
        raise BadRequestError("Field 'solve_budget_sec' must be a positive finite number")
    return min(val, cap)


def _strip_keys(item: dict[str, Any]) -> dict[str, Any]:
    out = from_ddb(item)
    out.pop("PK", None)
    out.pop("SK", None)
    return out


def load_event_bundle(table: Any, event_id: str) -> dict[str, Any]:
    """Load event#meta, sorted tables, and sorted guests from DynamoDB."""
    resp = table.get_item(Key={"PK": event_id, "SK": EVENT_META_SK})
    meta_raw = resp.get("Item")
    if not meta_raw:
        raise NotFoundError(f"Event '{event_id}' not found")
    meta = _strip_keys(meta_raw)

    raw_tables = [_strip_keys(it) for it in query_prefix(table, event_id, "table#")]
    raw_guests = [_strip_keys(it) for it in query_prefix(table, event_id, "guest#")]

    raw_tables.sort(key=lambda t: str(t["id"]))
    raw_guests.sort(key=lambda g: str(g["id"]))

    return {
        "meta": meta,
        "tables": raw_tables,
        "guests": raw_guests,
    }


def load_plan_version(table: Any, event_id: str, version: int) -> dict[str, Any]:
    """Load plan#<04d>#meta and all available flavor plans for a version."""
    meta_resp = table.get_item(Key={"PK": event_id, "SK": plan_meta_sk(version)})
    meta_raw = meta_resp.get("Item")
    if not meta_raw:
        raise NotFoundError(f"Plan version {version} not found for event '{event_id}'")
    meta = _strip_keys(meta_raw)

    plans: dict[str, dict[str, Any]] = {}
    for flavor in FLAVORS:
        f_resp = table.get_item(Key={"PK": event_id, "SK": plan_flavor_sk(version, flavor)})
        if "Item" in f_resp:
            plans[flavor] = _strip_keys(f_resp["Item"])
    return {"meta": meta, "plans": plans}


def compact_guest(guest: Guest) -> dict[str, Any]:
    """Serialize Guest to ultra-compact dict for Express Step Functions payloads."""
    d: dict[str, Any] = {
        "i": guest.id,
        "f": guest.family_id,
        "a": guest.age,
    }
    if guest.is_elder:
        d["e"] = 1
        if guest.elder_priority:
            d["ep"] = guest.elder_priority
    if guest.wheelchair:
        d["w"] = 1
    if guest.is_minor:
        d["m"] = 1
    if not guest.can_be_guardian:
        d["g"] = 0
    if guest.side != "both":
        d["s"] = guest.side[0]  # "b" | "g"
    if guest.diet != "veg":
        d["d"] = "j" if guest.diet == "jain" else "n"
    if guest.friend_group:
        d["fg"] = guest.friend_group
    if guest.feud_ids:
        d["fd"] = list(guest.feud_ids)
    if guest.is_late_rsvp:
        d["lr"] = 1
    if guest.frozen:
        d["fr"] = 1
    return d


def unpack_guest(data: dict[str, Any]) -> Guest:
    """Deserialize either a compact guest dict or a full Guest schema dict."""
    if "id" in data:
        return Guest.from_dict(data)
    side_map = {"b": "bride", "g": "groom", "o": "both"}
    diet_map = {"v": "veg", "j": "jain", "n": "non_veg"}
    age = int(data["a"])
    side = side_map.get(str(data.get("s", "o")), "both")
    diet = diet_map.get(str(data.get("d", "v")), "veg")
    return Guest(
        id=str(data["i"]),
        name=str(data.get("nm") or data["i"]),
        family_id=str(data["f"]),
        age=age,
        is_elder=bool(data.get("e", age >= 70)),
        elder_priority=int(data.get("ep", 0)),
        wheelchair=bool(data.get("w", False)),
        is_minor=bool(data.get("m", age < 18)),
        can_be_guardian=bool(data.get("g", age >= 18)),
        side=side,
        diet=diet,
        friend_group=data.get("fg"),
        feud_ids=list(data.get("fd", [])),
        is_late_rsvp=bool(data.get("lr", False)),
        frozen=bool(data.get("fr", False)),
        relation_note="",
    )


def compact_table(table: Table) -> dict[str, Any]:
    """Serialize Table to compact dict for Express Step Functions payloads."""
    d: dict[str, Any] = {
        "i": table.id,
        "x": round(table.x, 3),
        "y": round(table.y, 3),
        "c": table.capacity,
        "w": round(table.warmth, 4),
        "z": table.zone[0],  # "w" | "n" | "d"
    }
    if table.accessible:
        d["ac"] = 1
    if table.near_aisle:
        d["na"] = 1
    return d


def unpack_table(data: dict[str, Any]) -> Table:
    """Deserialize either a compact table dict or a full Table schema dict."""
    if "id" in data:
        return Table.from_dict(data)
    zone_map = {"w": "warm", "n": "neutral", "d": "draughty"}
    tid = str(data["i"])
    return Table(
        id=tid,
        x=float(data["x"]),
        y=float(data["y"]),
        capacity=int(data["c"]),
        accessible=bool(data.get("ac", False)),
        near_aisle=bool(data.get("na", False)),
        warmth=float(data.get("w", 0.0)),
        zone=zone_map.get(str(data.get("z", "n")), "neutral"),
        label=tid,
    )


def merge_and_sort_guests(
    existing_raw: list[dict[str, Any]],
    new_guests_raw: list[dict[str, Any]] | None = None,
    frozen_ids: list[str] | None = None,
) -> tuple[list[Guest], list[Guest]]:
    """Build sorted Guest list and validated new Guest objects.

    Both validate.py and save_plan.py/explain_conflict.py call this helper so
    guest index order matches CompactPlanResult.table_indices identically.
    """
    existing = [Guest.from_dict(g) for g in existing_raw]
    existing_ids = {g.id for g in existing}

    new_objs: list[Guest] = []
    if new_guests_raw:
        for raw in new_guests_raw:
            g = Guest.from_dict(raw)
            if g.id not in existing_ids:
                new_objs.append(g)

    frozen_set = set(frozen_ids or ())
    merged = existing + new_objs
    if frozen_set:
        for g in merged:
            if g.id in frozen_set:
                g.frozen = True
    merged.sort(key=lambda g: g.id)
    new_objs.sort(key=lambda g: g.id)
    return merged, new_objs


def json_byte_size(obj: Any) -> int:
    """Return compact UTF-8 JSON byte length of an object."""
    return len(json.dumps(obj, separators=(",", ":")).encode("utf-8"))


def parse_venue_tables_config(
    bundle: dict[str, Any],
) -> tuple[Venue, list[Table], SolverConfig]:
    """Deserialize venue, sorted tables, and config from a loaded event bundle."""
    meta = bundle["meta"]
    venue = Venue.from_dict(meta["venue"])
    tables = [Table.from_dict(t) for t in bundle["tables"]]
    tables.sort(key=lambda t: t.id)
    config = SolverConfig.from_dict(meta.get("config") or {})
    return venue, tables, config
