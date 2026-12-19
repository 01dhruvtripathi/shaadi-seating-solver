"""Step Functions Validate task handler (solve & repair modes).

Loads event context from DynamoDB, validates domain schemas (plus RepairRequest
in repair mode), computes table warmth, and returns a compact payload safely
under the 256 KB Express Step Functions limit.
"""

from __future__ import annotations

import time
from typing import Any

from lambdas.common import (
    BadRequestError,
    DEFAULT_SEEDS,
    MAX_GUESTS_PER_EVENT,
    NotFoundError,
    cap_budget_sec,
    compact_guest,
    compact_table,
    get_dynamodb_table,
    load_event_bundle,
    load_plan_version,
    log_json,
    merge_and_sort_guests,
    parse_venue_tables_config,
    validate_event_rules,
)
from solver.models import FLAVORS, RepairRequest
from solver.warmth import compute_table_warmth


def _resolve_seeds(event: dict[str, Any], default_seeds: list[int]) -> list[int]:
    if event.get("seeds") is not None:
        raw_seeds = event["seeds"]
        if not isinstance(raw_seeds, list) or not raw_seeds:
            raise BadRequestError("Field 'seeds' must be a non-empty list of integers")
        out: list[int] = []
        for s in raw_seeds:
            if isinstance(s, bool) or not isinstance(s, int):
                raise BadRequestError("All seeds must be integers")
            out.append(s)
        return out
    if event.get("seed") is not None:
        s = event["seed"]
        if isinstance(s, bool) or not isinstance(s, int):
            raise BadRequestError("Field 'seed' must be an integer")
        return [s]
    return list(default_seeds) if default_seeds else list(DEFAULT_SEEDS)


def handler(
    event: dict[str, Any],
    context: Any = None,
    *,
    table: Any = None,
) -> dict[str, Any]:
    """Validate solve or repair input and build compact SFN Map payload."""
    started_at = time.time()
    t0 = time.perf_counter()
    request_id = getattr(context, "aws_request_id", None) or event.get("request_id")
    mode = str(event.get("mode", "solve")).lower()
    if mode not in ("solve", "repair"):
        raise BadRequestError(f"Unsupported workflow mode: {mode!r}")

    event_id = event.get("event_id")
    if not isinstance(event_id, str) or not event_id.strip():
        raise BadRequestError("Field 'event_id' must be a non-empty string")
    event_id = event_id.strip()

    ddb = table if table is not None else get_dynamodb_table()
    bundle = load_event_bundle(ddb, event_id)
    meta = bundle["meta"]
    venue, tables, config = parse_venue_tables_config(bundle)
    if not tables:
        raise BadRequestError(f"Event '{event_id}' has no tables")

    warmed_tables = compute_table_warmth(tables, venue, config)
    budget_sec = cap_budget_sec(event.get("solve_budget_sec"), config)
    seeds = _resolve_seeds(event, list(config.seeds))

    base_version: int | None = None
    base_flavor: str | None = None
    move_penalty: float | None = None
    current_assignment: dict[str, str] | None = None
    frozen_ids: list[str] = []
    new_guests_full: list[dict[str, Any]] = []
    new_guest_ids: list[str] = []

    if mode == "repair":
        repair_payload = {
            "event_id": event_id,
            "base_version": event.get("base_version"),
            "base_flavor": event.get("base_flavor") or "comfort",
            "current_assignment": event.get("current_assignment") or {},
            "new_guests": event.get("new_guests") or [],
            "frozen_ids": event.get("frozen_ids") or [],
            "move_penalty": event.get("move_penalty"),
            "seed": event.get("seed"),
            "solve_budget_sec": event.get("solve_budget_sec"),
        }
        try:
            req = RepairRequest.from_dict(repair_payload)
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc

        base_flavor = req.base_flavor
        if base_flavor not in FLAVORS:
            raise BadRequestError(f"Invalid base_flavor: {base_flavor!r}")
        move_penalty = req.move_penalty

        # Resolve baseline assignment from explicit input or DynamoDB base version.
        if req.current_assignment and req.base_version is None:
            current_assignment = dict(req.current_assignment)
        else:
            raw_latest = meta.get("latest_version")
            target_version = req.base_version if req.base_version is not None else raw_latest
            if target_version is None:
                raise BadRequestError(
                    f"Event '{event_id}' has no solved base plan yet; run POST /solve first"
                )
            base_version = int(target_version)
            plan_bundle = load_plan_version(ddb, event_id, base_version)
            base_plan = plan_bundle["plans"].get(base_flavor)
            if not base_plan:
                raise NotFoundError(
                    f"Base flavor '{base_flavor}' not found in version {base_version} for '{event_id}'"
                )
            current_assignment = dict(base_plan["assignment"])

        existing_ids = {str(g["id"]) for g in bundle["guests"]}
        if len(req.new_guests) > MAX_GUESTS_PER_EVENT:
            raise BadRequestError(
                f"new_guests count ({len(req.new_guests)}) exceeds maximum allowed ({MAX_GUESTS_PER_EVENT})"
            )
        seen_new: set[str] = set()
        for ng in req.new_guests:
            if ng.id in seen_new:
                raise BadRequestError(f"Duplicate guest ID in new_guests: '{ng.id}'")
            if ng.id in existing_ids:
                raise BadRequestError(f"New guest ID '{ng.id}' already exists in event '{event_id}'")
            seen_new.add(ng.id)

        known_ids = existing_ids | seen_new
        frozen_ids = [
            fid for fid in dict.fromkeys(req.frozen_ids) if fid in existing_ids and fid in known_ids
        ]
        # Also include any pre-frozen existing guests so solver and diff agree.
        for g_raw in bundle["guests"]:
            if g_raw.get("frozen") and g_raw["id"] not in frozen_ids:
                frozen_ids.append(str(g_raw["id"]))

        merged_guests, new_objs = merge_and_sort_guests(
            bundle["guests"],
            [g.to_dict() for g in req.new_guests],
            frozen_ids=frozen_ids,
        )
        validate_event_rules(
            venue,
            warmed_tables,
            merged_guests,
            current_assignment=current_assignment,
        )
        new_guests_full = [g.to_dict() for g in new_objs]
        new_guest_ids = [g.id for g in new_objs]
    else:
        existing_ids = {str(g["id"]) for g in bundle["guests"]}
        raw_frozen = event.get("frozen_ids")
        raw_ca = event.get("current_assignment")

        parsed_frozen: list[str] = []
        if raw_frozen is not None:
            if not isinstance(raw_frozen, list) or not all(
                isinstance(x, str) and x.strip() for x in raw_frozen
            ):
                raise BadRequestError("Field 'frozen_ids' must be a list of non-empty guest ID strings")
            for fid in raw_frozen:
                clean_fid = fid.strip()
                if clean_fid not in existing_ids:
                    raise BadRequestError(f"Unknown guest ID '{clean_fid}' in frozen_ids")
                if clean_fid not in parsed_frozen:
                    parsed_frozen.append(clean_fid)

        parsed_ca: dict[str, str] | None = None
        if raw_ca is not None:
            if not isinstance(raw_ca, dict) or not all(
                isinstance(k, str) and isinstance(v, str) for k, v in raw_ca.items()
            ):
                raise BadRequestError("Field 'current_assignment' must map string guest IDs to string table IDs")
            parsed_ca = dict(raw_ca)

        if parsed_frozen and parsed_ca:
            frozen_ids = parsed_frozen
            current_assignment = parsed_ca
            merged_guests, _ = merge_and_sort_guests(bundle["guests"], frozen_ids=frozen_ids)
        else:
            merged_guests, _ = merge_and_sort_guests(bundle["guests"])

        validate_event_rules(
            venue,
            warmed_tables,
            merged_guests,
            current_assignment=parsed_ca,
        )

    validate_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    meta_payload: dict[str, Any] = {
        "event_id": event_id,
        "mode": mode,
        "request_id": request_id,
        "started_at": started_at,
        "validate_ms": validate_ms,
        "execution_arn": event.get("execution_arn"),
        "base_version": base_version,
        "base_flavor": base_flavor,
        "move_penalty": move_penalty,
        "frozen_ids": frozen_ids,
        "new_guests": new_guests_full,
        "new_guest_ids": new_guest_ids,
        "current_assignment": current_assignment,
    }

    result: dict[str, Any] = {
        "event_id": event_id,
        "mode": mode,
        "seeds": seeds,
        "solve_budget_sec": budget_sec,
        "meta": meta_payload,
        "venue": venue.to_dict(),
        "tables": [compact_table(t) for t in warmed_tables],
        "guests": [compact_guest(g) for g in merged_guests],
        "config": config.to_dict(),
        "current_assignment": current_assignment,
        "frozen_ids": frozen_ids,
        "move_penalty": move_penalty,
    }

    log_json(
        "INFO",
        "Validated workflow input",
        request_id=request_id,
        event_id=event_id,
        fn="validate",
        extra={
            "mode": mode,
            "guests": len(merged_guests),
            "tables": len(warmed_tables),
            "new_guests": len(new_guests_full),
            "frozen": len(frozen_ids),
            "seeds": seeds,
            "solve_budget_sec": budget_sec,
            "validate_ms": validate_ms,
        },
    )
    return result
