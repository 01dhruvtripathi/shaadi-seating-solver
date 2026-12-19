r"""Standalone adversarial QA & security audit suite (S2) for Shaadi Seating Solver.

Drives real backend/lambdas/api_handler.py, backend/lambdas/local_api.py (port 8792),
solver/, moto DynamoDB (optional), static XSS scans of frontend/src/, and runtime
checks of frontend/src/utils/csv.ts + csvImport.ts via esbuild/node without modifying
solver/, backend/, frontend/, or existing tests.

Usage:
    .\.venv-dev\Scripts\python.exe tools/adversarial_check.py
"""

from __future__ import annotations

import argparse
import concurrent.futures
import http.client
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
FRONTEND_DIR = REPO_ROOT / "frontend"
FRONTEND_SRC = FRONTEND_DIR / "src"
DATA_DIR = REPO_ROOT / "data"

for _p in (str(REPO_ROOT), str(BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lambdas import api_handler, local_api  # noqa: E402
from lambdas.common import InMemoryTable  # noqa: E402
from solver.anneal import solve_all_flavors, solve_single  # noqa: E402
from solver.config import SolverConfig  # noqa: E402
from solver.conflict import explain_conflicts  # noqa: E402
from solver.models import Fixture, Guest, Table, Venue  # noqa: E402

ISOLATED_PORT = 8792
WATCHDOG_SEC = 15.0
FIVE_MB = 5 * 1024 * 1024

XSS_PAYLOAD = "<script>alert(1)</script><img src=x onerror=alert(1)>"
SQLI_PAYLOAD = "'; DROP TABLE guests;--"
UNICODE_NAMES = ["आर्यन शर्मा 🎉", "Zoë Ñañez", "أحمد"]
LONG_NAME_500 = "A" * 500

LEAK_PATTERNS = [
    ("traceback", re.compile(r"Traceback \(most recent call last\)|File \".*\.py\"")),
    ("win_user_path", re.compile(r"C:\\\\?Users\\\\?", re.IGNORECASE)),
    ("unix_home_path", re.compile(r"/Users/|/home/[a-zA-Z0-9_-]+/")),
    ("env_leak", re.compile(r"AWS_SECRET_ACCESS_KEY|AWS_SESSION_TOKEN|AWS_ACCESS_KEY_ID")),
]


@dataclass
class CheckResult:
    group: str
    name: str
    status: str  # PASS | FAIL | WARN
    severity: str = ""  # P0 | P1 | P2 | ""
    detail: str = ""
    repro: str = ""


results: list[CheckResult] = []


def record(
    group: str,
    name: str,
    status: str,
    detail: str = "",
    *,
    severity: str = "",
    repro: str = "",
) -> None:
    results.append(CheckResult(group, name, status, severity, detail, repro))
    tag = f"[{status}]"
    sev = f" ({severity})" if severity else ""
    print(f"{tag:6s}{sev} {group} :: {name} -- {detail}")


def check_no_leak(text: str, *, context_label: str) -> str | None:
    """Return leak description if text contains traceback, path, or secret env names."""
    for label, pat in LEAK_PATTERNS:
        m = pat.search(text)
        if m:
            return f"leak({label}:{m.group(0)[:60]!r}) in {context_label}"
    for env_key in ("USERPROFILE", "APPDATA", "LOCALAPPDATA", "AWS_SECRET_ACCESS_KEY"):
        val = os.environ.get(env_key, "")
        if val and len(val) >= 6 and val.lower() in text.lower():
            return f"leak(env:{env_key}) in {context_label}"
    return None


def make_minimal_guest(gid: str = "G1", **overrides: Any) -> dict[str, Any]:
    g: dict[str, Any] = {
        "id": gid,
        "name": f"Guest {gid}",
        "family_id": "F1",
        "age": 30,
        "side": "bride",
        "diet": "veg",
    }
    g.update(overrides)
    return g


def make_minimal_event_payload(
    name: str = "Test Shaadi",
    guests: list[dict[str, Any]] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "name": name,
        "guests": guests if guests is not None else [make_minimal_guest("G1")],
    }
    payload.update(extra)
    return payload


def make_v2_event(
    method: str,
    path: str,
    body: Any = None,
    *,
    headers: dict[str, str] | None = None,
    qs: dict[str, str] | None = None,
) -> dict[str, Any]:
    evt: dict[str, Any] = {
        "requestContext": {"http": {"method": method}, "requestId": "adv-test-req"},
        "rawPath": path,
        "headers": headers or {},
        "queryStringParameters": qs,
        "isBase64Encoded": False,
    }
    if body is not None:
        evt["body"] = body if isinstance(body, str) else json.dumps(body, separators=(",", ":"))
    return evt


def call_api(
    table: Any,
    sfn: Any,
    method: str,
    path: str,
    body: Any = None,
    *,
    headers: dict[str, str] | None = None,
    qs: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], str, dict[str, Any] | None]:
    resp = api_handler.handler(
        make_v2_event(method, path, body, headers=headers, qs=qs),
        table=table,
        sfn_client=sfn,
        state_machine_arn=local_api.LOCAL_STATE_MACHINE_ARN,
    )
    status = int(resp["statusCode"])
    hdrs = {str(k).lower(): str(v) for k, v in (resp.get("headers") or {}).items()}
    raw = str(resp.get("body", ""))
    parsed = None
    try:
        parsed = json.loads(raw)
    except Exception:
        parsed = None
    if status >= 400:
        leak = check_no_leak(raw, context_label=f"{method} {path} -> {status}")
        if leak:
            record(
                "API-LEAK",
                f"{method} {path}",
                "FAIL",
                leak,
                severity="P1",
                repro=f"api_handler {method} {path}",
            )
    return status, hdrs, raw, parsed


def raw_http_request(
    port: int,
    method: str,
    path: str,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 15.0,
) -> tuple[int, dict[str, str], str]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        hdrs = dict(headers or {})
        conn.request(method, path, body=body, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        resp_hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, resp_hdrs, data.decode("utf-8", errors="replace")
    finally:
        conn.close()


def check_live_error_leak(label: str, status: int, body: str) -> None:
    if status >= 400:
        leak = check_no_leak(body, context_label=f"{label} -> {status}")
        if leak:
            record("API-LEAK", label, "FAIL", leak, severity="P1")


# ---------------------------------------------------------------------------
# Section 1: API adversarial matrix (api_handler + live local_api on 8792)
# ---------------------------------------------------------------------------

def run_api_tests() -> None:
    table = InMemoryTable()
    sfn = local_api.LocalStateMachine(table, parallel=True)

    # 1a. Malformed/empty/non-object JSON bodies on POST /events, /solve, /repair
    bad_bodies = [
        ("malformed_json", "{bad"),
        ("empty_body", ""),
        ("json_array", "[]"),
        ("json_null", "null"),
    ]
    for route in ("/events", "/solve", "/repair"):
        for label, raw_body in bad_bodies:
            st, _, raw, parsed = call_api(table, sfn, "POST", route, raw_body)
            ok = st == 400 and isinstance(parsed, dict) and "error" in parsed
            record(
                "API-HANDLER",
                f"{route} {label}",
                "PASS" if ok else "FAIL",
                f"status={st} code={parsed.get('code') if isinstance(parsed, dict) else None}",
                severity="" if ok else "P1",
                repro=f"POST {route} body={raw_body!r}",
            )

    # 1b. Deeply nested JSON (RecursionError handling)
    deep_json = "{" * 1200 + "}" * 1200
    st, _, raw, parsed = call_api(table, sfn, "POST", "/events", deep_json)
    if st == 400:
        record("API-HANDLER", "/events deep_nested_json", "PASS", f"status={st}")
    elif st == 500:
        record(
            "API-HANDLER",
            "/events deep_nested_json",
            "FAIL",
            f"status=500 (RecursionError caught as INTERNAL_ERROR instead of 400), body={raw[:120]}",
            severity="P2",
            repro='POST /events body="{"*1200 + "}"*1200',
        )
    else:
        record("API-HANDLER", "/events deep_nested_json", "FAIL", f"status={st}", severity="P1")

    # 1c. NaN / Infinity JSON constants
    nan_venue_body = (
        '{"name":"NaN Hall","venue":{"width_m":NaN,"height_m":18,"aisle_x_min":10,'
        '"aisle_x_max":12,"fixtures":[]},"guests":[{"id":"G1","name":"A","family_id":"F1","age":30}]}'
    )
    st, _, raw, parsed = call_api(table, sfn, "POST", "/events", nan_venue_body)
    record(
        "API-HANDLER",
        "/events venue_width_NaN",
        "PASS" if st == 400 else "FAIL",
        f"status={st} body={raw[:140]}",
        severity="" if st == 400 else "P1",
        repro="POST /events with venue.width_m=NaN",
    )

    inf_fx_body = (
        '{"name":"Inf Hall","venue":{"width_m":24,"height_m":18,"aisle_x_min":10,'
        '"aisle_x_max":12,"fixtures":[{"id":"H1","type":"heater","x":Infinity,"y":5,"weight":8}]},'
        '"guests":[{"id":"G1","name":"A","family_id":"F1","age":30}]}'
    )
    st, _, raw, parsed = call_api(table, sfn, "POST", "/events", inf_fx_body)
    record(
        "API-HANDLER",
        "/events fixture_x_Infinity",
        "PASS" if st == 400 else "FAIL",
        f"status={st} body={raw[:140]}",
        severity="" if st == 400 else "P1",
        repro="POST /events with fixture.x=Infinity",
    )

    # 1d. 5 MB body directly to api_handler
    big_body = "x" * FIVE_MB
    t0 = time.perf_counter()
    st, _, raw, parsed = call_api(table, sfn, "POST", "/events", big_body)
    ms = (time.perf_counter() - t0) * 1000
    ok = 400 <= st < 500 and isinstance(parsed, dict)
    record(
        "API-HANDLER",
        "/events 5MB_body",
        "PASS" if ok else "FAIL",
        f"status={st} code={parsed.get('code') if isinstance(parsed, dict) else None} in {ms:.1f}ms",
        severity="" if ok else "P1",
        repro="POST /events body='x'*(5*1024*1024)",
    )

    # 1e. 1,001 guests via POST /events (compact payload < 256 KB to test guest-count validator!)
    guests_1001 = [
        {"id": f"g{i}", "name": "A", "family_id": "f", "age": 30}
        for i in range(1001)
    ]
    compact_1001 = json.dumps({"name": "Big", "guests": guests_1001}, separators=(",", ":"))
    st, _, raw, parsed = call_api(table, sfn, "POST", "/events", compact_1001)
    ok = st == 400 and isinstance(parsed, dict) and "1000" in str(parsed.get("error", ""))
    record(
        "API-HANDLER",
        f"/events 1001_guests (bytes={len(compact_1001)})",
        "PASS" if ok else "FAIL",
        f"status={st} code={parsed.get('code') if isinstance(parsed, dict) else None} msg={str(parsed.get('error', ''))[:100] if isinstance(parsed, dict) else raw[:100]}",
        severity="" if ok else "P1",
        repro="POST /events with 1001 minimal guests",
    )

    # 1f. Duplicate guest IDs, duplicate table IDs, duplicate fixture IDs
    st, _, raw, parsed = call_api(
        table, sfn, "POST", "/events",
        make_minimal_event_payload(guests=[make_minimal_guest("G1"), make_minimal_guest("G1")]),
    )
    record(
        "API-HANDLER",
        "/events dup_guest_ids",
        "PASS" if st == 400 else "FAIL",
        f"status={st} msg={parsed.get('error') if isinstance(parsed, dict) else raw[:80]}",
        severity="" if st == 400 else "P1",
    )

    st, _, raw, parsed = call_api(
        table, sfn, "POST", "/events",
        make_minimal_event_payload(tables=[
            {"id": "T1", "x": 4, "y": 4, "capacity": 10},
            {"id": "T1", "x": 8, "y": 4, "capacity": 10},
        ]),
    )
    record(
        "API-HANDLER",
        "/events dup_table_ids",
        "PASS" if st == 400 else "FAIL",
        f"status={st} msg={parsed.get('error') if isinstance(parsed, dict) else raw[:80]}",
        severity="" if st == 400 else "P1",
    )

    st, _, raw, parsed = call_api(
        table, sfn, "POST", "/events",
        make_minimal_event_payload(venue={
            "name": "Hall",
            "width_m": 24,
            "height_m": 18,
            "aisle_x_min": 10,
            "aisle_x_max": 14,
            "fixtures": [
                {"id": "H1", "type": "heater", "x": 5, "y": 5, "weight": 8},
                {"id": "H1", "type": "door", "x": 12, "y": 0, "weight": 6},
            ],
        }),
    )
    record(
        "API-HANDLER",
        "/events dup_fixture_ids",
        "PASS" if st == 400 else "FAIL",
        f"status={st} msg={parsed.get('error') if isinstance(parsed, dict) else raw[:80]}",
        severity="" if st == 400 else "P1",
    )

    # 1g. Bad ages: -5, 150, true, 30.5
    for label, bad_age in [("-5", -5), ("150", 150), ("true", True), ("30.5", 30.5)]:
        st, _, raw, parsed = call_api(
            table, sfn, "POST", "/events",
            make_minimal_event_payload(guests=[make_minimal_guest("G1", age=bad_age)]),
        )
        record(
            "API-HANDLER",
            f"/events bad_age_{label}",
            "PASS" if st == 400 else "FAIL",
            f"status={st} msg={parsed.get('error') if isinstance(parsed, dict) else raw[:80]}",
            severity="" if st == 400 else "P1",
            repro=f"POST /events guest.age={bad_age!r}",
        )

    # 1h. Null coercion on optional string fields (relation_note: null -> "None"?)
    st, _, raw, parsed = call_api(
        table, sfn, "POST", "/events",
        make_minimal_event_payload(
            guests=[make_minimal_guest("G1", relation_note=None)],
            tables=[{"id": "T1", "x": 4, "y": 4, "capacity": 10, "label": None}],
        ),
    )
    if st == 200 and isinstance(parsed, dict):
        rn = parsed["guests"][0].get("relation_note")
        lbl = parsed["tables"][0].get("label")
        if rn == "None" or lbl == "None":
            record(
                "API-HANDLER",
                "/events null_string_coercion",
                "FAIL",
                f"null coerced to literal string 'None': relation_note={rn!r}, table.label={lbl!r}",
                severity="P2",
                repro="POST /events with guest.relation_note=null, table.label=null",
            )
        else:
            record("API-HANDLER", "/events null_string_coercion", "PASS", f"rn={rn!r} lbl={lbl!r}")
    else:
        record("API-HANDLER", "/events null_string_coercion", "PASS", f"rejected status={st}")

    # 1i. Unicode, 500-char names, SQLi, XSS payloads round-trip safely
    special_guests = [
        make_minimal_guest("GU1", name=UNICODE_NAMES[0], family_id="UNI"),
        make_minimal_guest("GU2", name=UNICODE_NAMES[1], family_id="UNI"),
        make_minimal_guest("GU3", name=UNICODE_NAMES[2], family_id="UNI"),
        make_minimal_guest("GSQL", name=SQLI_PAYLOAD, family_id=SQLI_PAYLOAD),
        make_minimal_guest("GXSS", name=XSS_PAYLOAD, family_id=XSS_PAYLOAD, relation_note=XSS_PAYLOAD),
    ]
    st, _, raw, parsed = call_api(
        table, sfn, "POST", "/events",
        make_minimal_event_payload(
            name=f"{XSS_PAYLOAD} {SQLI_PAYLOAD}"[:150],
            guests=special_guests,
        ),
    )
    if st == 200 and isinstance(parsed, dict):
        eid = parsed["event_id"]
        st2, _, _, plan_get = call_api(table, sfn, "GET", f"/plan/{eid}")
        names_got = {g["id"]: g["name"] for g in (plan_get or {}).get("guests", [])}
        exact_ok = (
            st2 == 200
            and names_got.get("GU1") == UNICODE_NAMES[0]
            and names_got.get("GU2") == UNICODE_NAMES[1]
            and names_got.get("GU3") == UNICODE_NAMES[2]
            and names_got.get("GSQL") == SQLI_PAYLOAD
            and names_got.get("GXSS") == XSS_PAYLOAD
        )
        record(
            "API-HANDLER",
            "/events unicode+sqli+xss_roundtrip",
            "PASS" if exact_ok else "FAIL",
            f"post={st} get={st2} exact_raw_roundtrip={exact_ok}",
            severity="" if exact_ok else "P1",
        )
    else:
        record(
            "API-HANDLER",
            "/events unicode+sqli+xss_roundtrip",
            "FAIL",
            f"post status={st} body={raw[:140]}",
            severity="P1",
        )

    # 500-char guest name and 500-char event name
    st_ev500, _, raw_ev500, _ = call_api(
        table, sfn, "POST", "/events",
        make_minimal_event_payload(name=LONG_NAME_500),
    )
    record(
        "API-HANDLER",
        "/events event_name_500_chars",
        "PASS" if st_ev500 == 400 else "FAIL",
        f"status={st_ev500} (expected 400 for >160 chars)",
        severity="" if st_ev500 == 400 else "P2",
    )

    st_g500, _, raw_g500, parsed_g500 = call_api(
        table, sfn, "POST", "/events",
        make_minimal_event_payload(guests=[make_minimal_guest("GLONG", name=LONG_NAME_500)]),
    )
    if st_g500 == 200 and isinstance(parsed_g500, dict):
        # Stored safely, though note unbounded guest name length as P2 advisory/bug
        got_len = len(parsed_g500["guests"][0]["name"])
        record(
            "API-HANDLER",
            "/events guest_name_500_chars",
            "WARN",
            f"status=200 stored raw len={got_len} (no crash, but guest.name/family_id/relation_note have no max-length cap in models.py)",
            severity="P2",
            repro="POST /events with guest.name='A'*500 (note: event.name rejects >160)",
        )
    elif st_g500 == 400:
        record("API-HANDLER", "/events guest_name_500_chars", "PASS", "status=400 cleanly rejected")
    else:
        record("API-HANDLER", "/events guest_name_500_chars", "FAIL", f"status={st_g500}", severity="P1")

    # 1j. Seed demo & test /solve + /repair validation + budget cap
    st, _, _, seed_resp = call_api(table, sfn, "POST", "/events/seed-demo", {"scenario": "baseline", "event_id": "adv-base"})
    assert st == 200 and seed_resp is not None
    st_s1, _, _, solve_resp = call_api(
        table, sfn, "POST", "/solve",
        {"event_id": "adv-base", "seed": 101, "solve_budget_sec": 999},
    )
    ok_cap = st_s1 == 200 and isinstance(solve_resp, dict) and solve_resp.get("feasible") is True
    record(
        "API-HANDLER",
        "/solve solve_budget_sec=999_capped",
        "PASS" if ok_cap else "FAIL",
        f"status={st_s1} feasible={solve_resp.get('feasible') if isinstance(solve_resp, dict) else None} elapsed={solve_resp.get('elapsed_sec') if isinstance(solve_resp, dict) else None}s",
        severity="" if ok_cap else "P1",
    )

    bad_solve_cases = [
        ("missing_event_id", {}),
        ("seed_string", {"event_id": "adv-base", "seed": "abc"}),
        ("seed_bool", {"event_id": "adv-base", "seed": True}),
        ("budget_negative", {"event_id": "adv-base", "solve_budget_sec": -1}),
        ("budget_zero", {"event_id": "adv-base", "solve_budget_sec": 0}),
        ("budget_NaN", '{"event_id":"adv-base","solve_budget_sec":NaN}'),
        ("budget_bool", {"event_id": "adv-base", "solve_budget_sec": True}),
        ("frozen_unknown", {"event_id": "adv-base", "frozen_ids": ["NO_SUCH_GUEST"]}),
    ]
    for label, payload in bad_solve_cases:
        st, _, raw, parsed = call_api(table, sfn, "POST", "/solve", payload)
        record(
            "API-HANDLER",
            f"/solve {label}",
            "PASS" if st == 400 else "FAIL",
            f"status={st} msg={parsed.get('error') if isinstance(parsed, dict) else raw[:80]}",
            severity="" if st == 400 else "P1",
            repro=f"POST /solve {payload!r}",
        )

    bad_repair_cases = [
        ("missing_event_id", {"new_guests": [make_minimal_guest("N1")]}),
        ("missing_new_guests", {"event_id": "adv-base"}),
        ("empty_new_guests", {"event_id": "adv-base", "new_guests": []}),
        ("move_penalty_neg", {"event_id": "adv-base", "new_guests": [make_minimal_guest("N1")], "move_penalty": -1}),
        ("move_penalty_NaN", '{"event_id":"adv-base","new_guests":[{"id":"N1","name":"N","family_id":"FN","age":30}],"move_penalty":NaN}'),
        ("move_penalty_Inf", '{"event_id":"adv-base","new_guests":[{"id":"N1","name":"N","family_id":"FN","age":30}],"move_penalty":Infinity}'),
        ("seed_string", {"event_id": "adv-base", "new_guests": [make_minimal_guest("N1")], "seed": "abc"}),
        ("budget_neg", {"event_id": "adv-base", "new_guests": [make_minimal_guest("N1")], "solve_budget_sec": -1}),
        ("budget_NaN", '{"event_id":"adv-base","new_guests":[{"id":"N1","name":"N","family_id":"FN","age":30}],"solve_budget_sec":NaN}'),
        ("base_version_str", {"event_id": "adv-base", "new_guests": [make_minimal_guest("N1")], "base_version": "abc"}),
        ("base_version_zero", {"event_id": "adv-base", "new_guests": [make_minimal_guest("N1")], "base_version": 0}),
    ]
    for label, payload in bad_repair_cases:
        st, _, raw, parsed = call_api(table, sfn, "POST", "/repair", payload)
        record(
            "API-HANDLER",
            f"/repair {label}",
            "PASS" if st == 400 else "FAIL",
            f"status={st} msg={parsed.get('error') if isinstance(parsed, dict) else raw[:80]}",
            severity="" if st == 400 else "P1",
            repro=f"POST /repair {payload!r}",
        )

    # POST /repair pushing total > 1000 guests (400 existing + 601 new)
    new_601 = [{"id": f"n{i}", "name": "N", "family_id": "fn", "age": 30} for i in range(601)]
    st, _, raw, parsed = call_api(
        table, sfn, "POST", "/repair",
        {"event_id": "adv-base", "new_guests": new_601},
    )
    record(
        "API-HANDLER",
        "/repair total_1001_guests",
        "PASS" if st == 400 else "FAIL",
        f"status={st} code={parsed.get('code') if isinstance(parsed, dict) else None}",
        severity="" if st == 400 else "P1",
    )

    # 1k. GET /plan version param edge cases
    for label, ver, expected_ok in [
        ("neg", "-1", {400}),
        ("zero", "0", {400}),
        ("abc", "abc", {400}),
        ("float", "1.5", {400}),
        ("missing_ver", "9999", {404}),
        ("underscore", "1_0", {400, 404}),
    ]:
        st, _, raw, parsed = call_api(table, sfn, "GET", "/plan/adv-base", qs={"version": ver})
        ok = st in expected_ok
        detail = f"status={st}"
        if label == "underscore" and st == 404:
            detail += " (Python int('1_0') parsed as 10 instead of rejecting)"
            record("API-HANDLER", f"GET /plan version={label}", "WARN", detail, severity="P2")
        else:
            record(
                "API-HANDLER",
                f"GET /plan version={label}",
                "PASS" if ok else "FAIL",
                detail,
                severity="" if ok else "P2",
            )

    # 1l. CORS preflight: unknown Origin vs allowed Origin
    st, hdrs, _, _ = call_api(
        table, sfn, "OPTIONS", "/solve",
        headers={"Origin": "https://evil.example"},
    )
    acao = hdrs.get("access-control-allow-origin")
    record(
        "API-CORS",
        "OPTIONS evil.example",
        "PASS" if (st == 200 and acao is None) else "FAIL",
        f"status={st} ACAO={acao!r}",
        severity="" if acao is None else "P0",
    )

    allowed = "http://localhost:5173"
    st, hdrs, _, _ = call_api(
        table, sfn, "OPTIONS", "/solve",
        headers={"Origin": allowed},
    )
    acao = hdrs.get("access-control-allow-origin")
    record(
        "API-CORS",
        "OPTIONS allowed_origin",
        "PASS" if (st == 200 and acao == allowed and acao != "*") else "FAIL",
        f"status={st} ACAO={acao!r} vary={hdrs.get('vary')!r}",
        severity="" if (acao == allowed and acao != "*") else "P1",
    )

    # -----------------------------------------------------------------------
    # Live local_api.py on isolated port 8792
    # -----------------------------------------------------------------------
    server = local_api.create_server("127.0.0.1", ISOLATED_PORT, seed_baseline=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        # Health check
        st, hdrs, body = raw_http_request(ISOLATED_PORT, "GET", "/health")
        record(
            "LOCAL-API",
            "GET /health startup",
            "PASS" if st == 200 else "FAIL",
            f"status={st} body={body[:80]}",
        )

        # CORS on live server
        st, hdrs, _ = raw_http_request(
            ISOLATED_PORT, "OPTIONS", "/solve",
            headers={"Origin": "https://evil.example"},
        )
        acao = hdrs.get("access-control-allow-origin")
        record(
            "LOCAL-API",
            "OPTIONS evil.example",
            "PASS" if acao is None else "FAIL",
            f"status={st} ACAO={acao!r}",
            severity="" if acao is None else "P0",
        )
        st, hdrs, _ = raw_http_request(
            ISOLATED_PORT, "OPTIONS", "/solve",
            headers={"Origin": "http://localhost:5173"},
        )
        acao = hdrs.get("access-control-allow-origin")
        record(
            "LOCAL-API",
            "OPTIONS allowed_origin",
            "PASS" if acao == "http://localhost:5173" else "FAIL",
            f"status={st} ACAO={acao!r}",
            severity="" if acao == "http://localhost:5173" else "P1",
        )

        # 5 MB HTTP POST to live local_api.py (test single request + keep-alive!)
        big_bytes = b"x" * FIVE_MB
        try:
            st, hdrs, body = raw_http_request(
                ISOLATED_PORT, "POST", "/events",
                body=big_bytes,
                headers={"Content-Type": "application/json", "Content-Length": str(len(big_bytes))},
                timeout=10.0,
            )
            check_live_error_leak("POST /events 5MB", st, body)
            ok = 400 <= st < 500
            conn_hdr = hdrs.get("connection", "")
            record(
                "LOCAL-API",
                "POST /events 5MB_body",
                "PASS" if ok else "FAIL",
                f"status={st} connection={conn_hdr!r} body={body[:100]}",
                severity="" if ok else "P1",
                repro="POST http://127.0.0.1:8792/events with 5MB body",
            )
        except Exception as exc:
            record(
                "LOCAL-API",
                "POST /events 5MB_body",
                "FAIL",
                f"client raised {type(exc).__name__}: {exc} (local_api only reads 4096B and replies without Connection: close)",
                severity="P1",
                repro="POST http://127.0.0.1:8792/events with 5MB body",
            )

        # Test HTTP/1.1 keep-alive immediately after oversized Content-Length
        try:
            conn = http.client.HTTPConnection("127.0.0.1", ISOLATED_PORT, timeout=5.0)
            payload_small = b"y" * (270 * 1024)  # just over 256 KB + 1024 (max_read)
            conn.putrequest("POST", "/events")
            conn.putheader("Content-Type", "application/json")
            conn.putheader("Content-Length", str(len(payload_small)))
            conn.putheader("Connection", "keep-alive")
            conn.endheaders()
            conn.send(payload_small)
            r1 = conn.getresponse()
            b1 = r1.read().decode("utf-8", errors="replace")
            conn.request("GET", "/health")
            r2 = conn.getresponse()
            b2 = r2.read().decode("utf-8", errors="replace")
            conn.close()
            if r1.status == 400 and r2.status == 200:
                record("LOCAL-API", "keepalive_after_oversized_body", "PASS", f"r1={r1.status} r2={r2.status}")
            else:
                record(
                    "LOCAL-API",
                    "keepalive_after_oversized_body",
                    "FAIL",
                    f"r1={r1.status} r2={r2.status} r2_body={b2[:80]} (unread bytes corrupt keep-alive socket)",
                    severity="P2",
                    repro="HTTP/1.1 keep-alive POST 270KB then GET /health on same socket",
                )
        except Exception as exc:
            record(
                "LOCAL-API",
                "keepalive_after_oversized_body",
                "FAIL",
                f"keep-alive second request failed with {type(exc).__name__}: {exc} (local_api leaves unread body without closing connection)",
                severity="P2",
                repro="HTTP/1.1 keep-alive POST 270KB then GET /health on same socket",
            )

        # Verify server is still alive after 5 MB body
        st, _, body = raw_http_request(ISOLATED_PORT, "GET", "/health")
        record("LOCAL-API", "GET /health alive_after_5MB", "PASS" if st == 200 else "FAIL", f"status={st}")

        # Non-numeric / negative / underscore Content-Length via raw socket
        for label, cl_val in [("abc", "abc"), ("neg_-5", "-5"), ("underscore_10_0", "10_0")]:
            try:
                sock = socket.create_connection(("127.0.0.1", ISOLATED_PORT), timeout=5.0)
                req = (
                    f"POST /events HTTP/1.1\r\n"
                    f"Host: 127.0.0.1:{ISOLATED_PORT}\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Content-Length: {cl_val}\r\n"
                    f"Connection: close\r\n\r\n"
                    f"{'{}' if cl_val != '10_0' else 'x' * 100}"
                ).encode("ascii")
                sock.sendall(req)
                chunks = []
                while True:
                    c = sock.recv(4096)
                    if not c:
                        break
                    chunks.append(c)
                sock.close()
                raw_resp = b"".join(chunks).decode("utf-8", errors="replace")
                status_line = raw_resp.splitlines()[0] if raw_resp else ""
                check_live_error_leak(f"Content-Length:{cl_val}", 400, raw_resp)
                if label == "underscore_10_0":
                    ok = "400" in status_line
                    record(
                        "LOCAL-API",
                        f"Content-Length={label}",
                        "PASS" if ok else "WARN",
                        f"{status_line} (Python int('10_0') parses as 100)",
                        severity="" if ok else "P2",
                    )
                else:
                    ok = "400" in status_line
                    record(
                        "LOCAL-API",
                        f"Content-Length={label}",
                        "PASS" if ok else "FAIL",
                        status_line,
                        severity="" if ok else "P1",
                    )
            except Exception as exc:
                record("LOCAL-API", f"Content-Length={label}", "FAIL", f"{type(exc).__name__}: {exc}", severity="P1")

        # Slowloris-style partial Content-Length header check (capped at 2s wait)
        # Verify server remains responsive on another thread while one socket sends partial headers.
        slow_sock = socket.create_connection(("127.0.0.1", ISOLATED_PORT), timeout=5.0)
        try:
            slow_sock.sendall(b"GET /health HTTP/1.1\r\nHost: 127.0.0.1\r\n")
            time.sleep(0.2)
            st, _, _ = raw_http_request(ISOLATED_PORT, "GET", "/health", timeout=3.0)
            record(
                "LOCAL-API",
                "slowloris_concurrent_health",
                "PASS" if st == 200 else "FAIL",
                f"other client status={st} (ThreadingHTTPServer handles concurrency; note no socket read timeout in BaseHTTPRequestHandler)",
            )
        finally:
            slow_sock.close()

        # Path traversal checks
        traversal_paths = [
            "/plan/../../etc/passwd",
            "/plan/..%2F..%2Fetc%2Fpasswd",
            "/plan/..%5C..%5Cwindows%5Cwin.ini",
            "/../../etc/passwd",
        ]
        for tp in traversal_paths:
            st, _, body = raw_http_request(ISOLATED_PORT, "GET", tp)
            check_live_error_leak(f"GET {tp}", st, body)
            ok = st in (400, 404) and "root:" not in body and "[extensions]" not in body
            record(
                "LOCAL-API",
                f"path_traversal {tp}",
                "PASS" if ok else "FAIL",
                f"status={st}",
                severity="" if ok else "P0",
            )

        # Unsupported HTTP method (DELETE /health)
        st, hdrs, body = raw_http_request(ISOLATED_PORT, "DELETE", "/health")
        if st in (404, 405):
            record("LOCAL-API", "DELETE /health", "PASS", f"status={st}")
        else:
            is_html = "<html" in body.lower() or "<!doctype html" in body.lower()
            record(
                "LOCAL-API",
                "DELETE /health",
                "WARN",
                f"status={st} html={is_html} (BaseHTTPRequestHandler default 501 HTML instead of JSON 404/405)",
                severity="P2",
            )

        # 15 rapid concurrent requests against /health, /events, /solve
        def _burst_task(i: int) -> tuple[str, int, str]:
            if i % 3 == 0:
                s, _, b = raw_http_request(ISOLATED_PORT, "GET", "/health", timeout=15.0)
                return ("health", s, b)
            if i % 3 == 1:
                ev = json.dumps(make_minimal_event_payload(name=f"Burst {i}")).encode("utf-8")
                s, _, b = raw_http_request(
                    ISOLATED_PORT, "POST", "/events",
                    body=ev,
                    headers={"Content-Type": "application/json", "Content-Length": str(len(ev))},
                    timeout=15.0,
                )
                return ("events", s, b)
            sv = json.dumps({"event_id": "demo-baseline", "seed": 101 + i, "solve_budget_sec": 0.6}).encode("utf-8")
            s, _, b = raw_http_request(
                ISOLATED_PORT, "POST", "/solve",
                body=sv,
                headers={"Content-Type": "application/json", "Content-Length": str(len(sv))},
                timeout=30.0,
            )
            return ("solve", s, b)

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            burst_out = list(pool.map(_burst_task, range(15)))
        bad_burst = [(k, s, b[:120]) for (k, s, b) in burst_out if s >= 500 or s not in (200, 409)]
        for k, s, b in burst_out:
            check_live_error_leak(f"burst:{k}", s, b)
        solve_versions = []
        for k, s, b in burst_out:
            if k == "solve" and s == 200:
                try:
                    solve_versions.append(json.loads(b).get("version"))
                except Exception:
                    pass
        dup_versions = len(solve_versions) != len(set(solve_versions))
        if not bad_burst and not dup_versions:
            record(
                "LOCAL-API",
                "15_rapid_concurrent_requests",
                "PASS",
                f"all 15 clean (statuses={[s for _, s, _ in burst_out]}, solve_versions={sorted(v for v in solve_versions if v is not None)})",
            )
        else:
            record(
                "LOCAL-API",
                "15_rapid_concurrent_requests",
                "FAIL",
                f"bad={bad_burst} solve_versions={solve_versions} dup_versions={dup_versions}",
                severity="P1",
            )
    finally:
        server.shutdown()
        server.server_close()

    # 1m. Concurrent version saves on moto DynamoDB!
    try:
        import boto3
        from moto import mock_aws

        with mock_aws():
            ddb_res = boto3.resource("dynamodb", region_name="ap-south-1")
            moto_table = ddb_res.create_table(
                TableName="shaadi-adv-test",
                KeySchema=[
                    {"AttributeName": "PK", "KeyType": "HASH"},
                    {"AttributeName": "SK", "KeyType": "RANGE"},
                ],
                AttributeDefinitions=[
                    {"AttributeName": "PK", "AttributeType": "S"},
                    {"AttributeName": "SK", "AttributeType": "S"},
                ],
                BillingMode="PAY_PER_REQUEST",
            )
            moto_sfn = local_api.LocalStateMachine(moto_table, parallel=False)
            st, _, _, _ = call_api(
                moto_table, moto_sfn, "POST", "/events/seed-demo",
                {"scenario": "baseline", "event_id": "moto-race"},
            )
            assert st == 200

            def _moto_solve(i: int) -> tuple[int, int | None, str]:
                s, _, r, p = call_api(
                    moto_table, moto_sfn, "POST", "/solve",
                    {"event_id": "moto-race", "seed": 101 + i, "solve_budget_sec": 0.4},
                )
                return (s, p.get("version") if isinstance(p, dict) else None, r[:120])

            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                moto_out = list(pool.map(_moto_solve, range(4)))
            statuses = [s for s, _, _ in moto_out]
            vers = [v for s, v, _ in moto_out if s == 200 and v is not None]
            has_500 = any(s >= 500 for s in statuses)
            dup_v = len(vers) != len(set(vers))
            record(
                "MOTO-DDB",
                "concurrent_4_solve_version_saves",
                "PASS" if (not has_500 and not dup_v) else "FAIL",
                f"statuses={statuses} versions={sorted(vers)} dup={dup_v}",
                severity="" if (not has_500 and not dup_v) else "P1",
            )
    except Exception as exc:
        record("MOTO-DDB", "concurrent_4_solve_version_saves", "FAIL", f"{type(exc).__name__}: {exc}", severity="P1")


# ---------------------------------------------------------------------------
# Section 2: Solver adversarial matrix (hard 15s subprocess watchdog per case)
# ---------------------------------------------------------------------------

def _base_venue(heaters_on: bool = True) -> Venue:
    return Venue(
        name="Test Hall",
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=[
            Fixture(id="H1", type="heater", x=9.0, y=9.0, weight=8.0, enabled=heaters_on),
            Fixture(id="D1", type="door", x=12.0, y=0.0, weight=10.0, enabled=True),
        ],
    )


def _run_solver_case_in_process(case_name: str) -> dict[str, Any]:
    t0 = time.perf_counter()
    cfg = SolverConfig()

    if case_name == "capacity_shortage":
        guests = [Guest(id=f"G{i}", name=f"G{i}", family_id="F1", age=30) for i in range(12)]
        tables = [Table(id="T1", x=9.0, y=9.0, capacity=10, accessible=True)]
        venue = _base_venue()
        res = solve_single(guests, tables, venue, cfg, budget_sec=1.5)
        rep = explain_conflicts(guests, tables, venue, config=cfg)
        return {
            "ok": res.hard_violations > 0 and not rep.feasible and any(c.kind == "capacity" for c in rep.conflicts),
            "detail": f"hv={res.hard_violations} rep.feasible={rep.feasible} kinds={[c.kind for c in rep.conflicts]} elapsed={time.perf_counter()-t0:.2f}s",
        }

    if case_name == "wc_shortage":
        guests = [Guest(id=f"W{i}", name=f"W{i}", family_id="F1", age=40, wheelchair=True) for i in range(5)]
        tables = [
            Table(id="T1", x=9.0, y=9.0, capacity=10, accessible=True),
            Table(id="T2", x=15.0, y=9.0, capacity=10, accessible=False),
        ]
        venue = _base_venue()
        res = solve_single(guests, tables, venue, cfg, budget_sec=1.5)
        rep = explain_conflicts(guests, tables, venue, config=cfg)
        return {
            "ok": res.hard_violations > 0 and not rep.feasible and any("wheelchair" in c.kind for c in rep.conflicts),
            "detail": f"hv={res.hard_violations} rep.feasible={rep.feasible} kinds={[c.kind for c in rep.conflicts]} elapsed={time.perf_counter()-t0:.2f}s",
        }

    if case_name == "elder_draughty_shortage":
        venue = Venue(
            name="Freezer",
            width_m=24.0,
            height_m=18.0,
            aisle_x_min=10.5,
            aisle_x_max=13.5,
            fixtures=[Fixture(id="D1", type="door", x=9.0, y=9.0, weight=15.0, enabled=True)],
        )
        guests = [Guest(id=f"E{i}", name=f"E{i}", family_id="F1", age=78) for i in range(4)]
        tables = [Table(id="T1", x=9.0, y=9.0, capacity=10, accessible=True)]
        res = solve_single(guests, tables, venue, cfg, budget_sec=1.5)
        rep = explain_conflicts(guests, tables, venue, config=cfg)
        return {
            "ok": res.hard_violations > 0 and not rep.feasible and any(c.kind == "elder_draughty" for c in rep.conflicts),
            "detail": f"hv={res.hard_violations} rep.feasible={rep.feasible} kinds={[c.kind for c in rep.conflicts]} elapsed={time.perf_counter()-t0:.2f}s",
        }

    if case_name == "self_feud":
        venue = _base_venue()
        guests = [Guest(id="G1", name="Self", family_id="F1", age=30, feud_ids=["G1"])]
        tables = [Table(id="T1", x=9.0, y=9.0, capacity=10, accessible=True)]
        res = solve_single(guests, tables, venue, cfg, budget_sec=1.0)
        rep = explain_conflicts(guests, tables, venue, config=cfg)
        # Note: API rejects self-feud with 400; solver.cost may or may not count self-feud while explainer flags it
        return {
            "ok": (not rep.feasible and any(c.kind == "feud" for c in rep.conflicts)),
            "detail": f"solver_hv={res.hard_violations} rep.feasible={rep.feasible} rep_kinds={[c.kind for c in rep.conflicts]} elapsed={time.perf_counter()-t0:.2f}s",
            "note_solver_missed": res.hard_violations == 0,
        }

    if case_name == "k6_clique_3_tables":
        ids = [f"G{i}" for i in range(6)]
        guests = [
            Guest(id=gid, name=gid, family_id=f"F{i}", age=30, feud_ids=[x for x in ids if x != gid])
            for i, gid in enumerate(ids)
        ]
        tables = [Table(id=f"T{i}", x=5.0 + i * 4, y=9.0, capacity=10) for i in range(3)]
        venue = _base_venue()
        res = solve_single(guests, tables, venue, cfg, budget_sec=1.5)
        rep = explain_conflicts(guests, tables, venue, config=cfg)
        return {
            "ok": res.hard_violations > 0 and not rep.feasible and any(c.kind == "feud" for c in rep.conflicts),
            "detail": f"hv={res.hard_violations} rep.feasible={rep.feasible} summary={rep.summary[:100]} elapsed={time.perf_counter()-t0:.2f}s",
        }

    if case_name == "all_guests_locked_repair":
        raw = json.loads((DATA_DIR / "demo_baseline.json").read_text(encoding="utf-8"))
        venue = Venue.from_dict(raw["venue"])
        tables = [Table.from_dict(t) for t in raw["tables"]]
        tables.sort(key=lambda t: t.id)
        guests = [Guest.from_dict(g) for g in raw["guests"]]
        guests.sort(key=lambda g: g.id)
        late = [Guest.from_dict(g) for g in raw["late_rsvp_demo"]]
        base = solve_single(guests, tables, venue, cfg, seed=101, flavor="comfort", budget_sec=2.0)
        assert base.hard_violations == 0, f"baseline infeasible hv={base.hard_violations}"
        ca = {guests[i].id: tables[base.table_indices[i]].id for i in range(len(guests))}
        frozen_all = [g.id for g in guests]
        merged = sorted(guests + late, key=lambda g: g.id)
        rep_res = solve_single(
            merged, tables, venue, cfg, seed=101, flavor="fewest_changes",
            budget_sec=2.5, current_assignment=ca, frozen_ids=frozen_all, repair_mode=True,
        )
        frozen_set = set(frozen_all)
        frozen_moved = sum(
            1 for i, g in enumerate(merged)
            if g.id in frozen_set and tables[rep_res.table_indices[i]].id != ca[g.id]
        )
        rep = explain_conflicts(merged, tables, venue, config=cfg, frozen_ids=frozen_all, current_assignment=ca)
        return {
            "ok": frozen_moved == 0,
            "detail": f"hv={rep_res.hard_violations} moved={rep_res.moved_count} frozen_moved={frozen_moved} explainer_feasible={rep.feasible} elapsed={time.perf_counter()-t0:.2f}s",
        }

    if case_name == "zero_free_seats_plus_one":
        venue = _base_venue()
        tables = [
            Table(id="T1", x=9.0, y=9.0, capacity=10, accessible=True),
            Table(id="T2", x=15.0, y=9.0, capacity=10, accessible=True),
        ]
        guests = [Guest(id=f"G{i:02d}", name=f"G{i}", family_id=f"F{i//5}", age=30) for i in range(20)]
        guests.sort(key=lambda g: g.id)
        base = solve_single(guests, tables, venue, cfg, seed=101, flavor="comfort", budget_sec=1.0)
        ca = {guests[i].id: tables[base.table_indices[i]].id for i in range(len(guests))}
        late = Guest(id="LATE1", name="Late", family_id="FL", age=30, is_late_rsvp=True)
        merged = sorted(guests + [late], key=lambda g: g.id)
        rep_res = solve_single(
            merged, tables, venue, cfg, seed=101, flavor="fewest_changes",
            budget_sec=1.5, current_assignment=ca, frozen_ids=[], repair_mode=True,
        )
        rep = explain_conflicts(merged, tables, venue, config=cfg, current_assignment=ca)
        return {
            "ok": base.hard_violations == 0 and rep_res.hard_violations > 0 and not rep.feasible and any(c.kind == "capacity" and c.deficit == 1 for c in rep.conflicts),
            "detail": f"base_hv={base.hard_violations} repair_hv={rep_res.hard_violations} rep.feasible={rep.feasible} conflicts={[(c.kind, c.deficit) for c in rep.conflicts]} elapsed={time.perf_counter()-t0:.2f}s",
        }

    if case_name == "family_larger_than_table":
        venue = _base_venue()
        tables = [
            Table(id="T1", x=9.0, y=9.0, capacity=10, accessible=True),
            Table(id="T2", x=15.0, y=9.0, capacity=10, accessible=True),
        ]
        guests = [Guest(id=f"G{i:02d}", name=f"G{i}", family_id="HUGE", age=30) for i in range(15)]
        res = solve_single(guests, tables, venue, cfg, seed=101, flavor="family", budget_sec=1.5)
        return {
            "ok": res.hard_violations == 0,
            "detail": f"hv={res.hard_violations} family_split_cost={res.cost.family_split} elapsed={time.perf_counter()-t0:.2f}s",
        }

    if case_name == "everyone_feuding_k12":
        ids = [f"G{i:02d}" for i in range(12)]
        guests = [
            Guest(id=gid, name=gid, family_id=f"F{i}", age=30, feud_ids=[x for x in ids if x != gid])
            for i, gid in enumerate(ids)
        ]
        tables = [Table(id=f"T{i}", x=4.0 + i * 4, y=9.0, capacity=10) for i in range(4)]
        venue = _base_venue()
        t_s0 = time.perf_counter()
        res = solve_single(guests, tables, venue, cfg, budget_sec=1.5)
        t_s = time.perf_counter() - t_s0
        t_e0 = time.perf_counter()
        rep = explain_conflicts(guests, tables, venue, config=cfg)
        t_e = time.perf_counter() - t_e0
        return {
            "ok": res.hard_violations > 0 and not rep.feasible and t_e < 5.0,
            "detail": f"hv={res.hard_violations} solve={t_s:.2f}s explain={t_e:.3f}s summary={rep.summary[:95]}",
        }

    if case_name == "everyone_feuding_k25_stress":
        ids = [f"G{i:02d}" for i in range(25)]
        guests = [
            Guest(id=gid, name=gid, family_id=f"F{i}", age=30, feud_ids=[x for x in ids if x != gid])
            for i, gid in enumerate(ids)
        ]
        tables = [Table(id=f"T{i}", x=4.0 + i * 4, y=9.0, capacity=10) for i in range(4)]
        venue = _base_venue()
        t_e0 = time.perf_counter()
        rep = explain_conflicts(guests, tables, venue, config=cfg)
        t_e = time.perf_counter() - t_e0
        return {
            "ok": not rep.feasible and t_e < 5.0,
            "detail": f"explain={t_e:.3f}s summary={rep.summary[:95]}",
        }

    if case_name == "single_guest":
        venue = _base_venue()
        tables = [Table(id="T1", x=9.0, y=9.0, capacity=10, accessible=True)]
        guests = [Guest(id="G1", name="Solo", family_id="F1", age=30)]
        out = solve_all_flavors(guests, tables, venue, cfg, budget_sec=1.5)
        ok = all(r.hard_violations == 0 and r.table_indices == [0] for r in out.values())
        return {"ok": ok, "detail": f"flavors_hv={ {k: v.hard_violations for k, v in out.items()} } elapsed={time.perf_counter()-t0:.2f}s"}

    if case_name == "zero_guests":
        venue = _base_venue()
        tables = [Table(id="T1", x=9.0, y=9.0, capacity=10)]
        r1 = solve_single([], tables, venue, cfg, budget_sec=1.0)
        r2 = solve_single([], [], venue, cfg, budget_sec=1.0)
        rep = explain_conflicts([], [], venue, config=cfg)
        ok = r1.hard_violations == 0 and r2.hard_violations == 0 and r1.table_indices == [] and rep.feasible
        return {"ok": ok, "detail": f"r1_hv={r1.hard_violations} r2_hv={r2.hard_violations} rep.feasible={rep.feasible}"}

    if case_name == "zero_tables":
        venue = _base_venue()
        guests = [Guest(id="G1", name="G1", family_id="F1", age=30)]
        try:
            solve_single(guests, [], venue, cfg, budget_sec=1.0)
            return {"ok": False, "detail": "expected ValueError for 1 guest + 0 tables"}
        except ValueError as exc:
            rep = explain_conflicts(guests, [], venue, config=cfg)
            return {"ok": not rep.feasible, "detail": f"clean ValueError({exc!r}) rep.feasible={rep.feasible}"}

    raise ValueError(f"Unknown solver case: {case_name}")


def run_solver_tests() -> None:
    cases = [
        "capacity_shortage",
        "wc_shortage",
        "elder_draughty_shortage",
        "self_feud",
        "k6_clique_3_tables",
        "all_guests_locked_repair",
        "zero_free_seats_plus_one",
        "family_larger_than_table",
        "everyone_feuding_k12",
        "everyone_feuding_k25_stress",
        "single_guest",
        "zero_guests",
        "zero_tables",
    ]
    for case in cases:
        try:
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--solver-case", case],
                capture_output=True,
                text=True,
                timeout=WATCHDOG_SEC,
            )
        except subprocess.TimeoutExpired:
            record(
                "SOLVER",
                case,
                "FAIL",
                f"TIMED OUT (> {WATCHDOG_SEC:.0f}s hard watchdog)",
                severity="P0",
                repro=f"{sys.executable} tools/adversarial_check.py --solver-case {case}",
            )
            continue

        if proc.returncode != 0:
            record(
                "SOLVER",
                case,
                "FAIL",
                f"rc={proc.returncode} stderr={proc.stderr.strip()[:200]}",
                severity="P1",
                repro=f"{sys.executable} tools/adversarial_check.py --solver-case {case}",
            )
            continue

        last_line = [ln for ln in proc.stdout.splitlines() if ln.strip()][-1]
        data = json.loads(last_line)
        if data.get("note_solver_missed"):
            record(
                "SOLVER",
                case,
                "WARN",
                f"{data['detail']} (API blocks self-feud w/ 400; explainer detects it; direct solver.cost ignores self-edge)",
                severity="P2",
            )
        else:
            record(
                "SOLVER",
                case,
                "PASS" if data.get("ok") else "FAIL",
                str(data.get("detail", "")),
                severity="" if data.get("ok") else "P1",
                repro="" if data.get("ok") else f"{sys.executable} tools/adversarial_check.py --solver-case {case}",
            )


# ---------------------------------------------------------------------------
# Section 3: XSS static scan + CSV formula injection dynamic runtime test
# ---------------------------------------------------------------------------

def run_xss_and_csv_tests() -> None:
    # 3a. Static grep across frontend/src/ (excluding __tests__)
    patterns = [
        ("dangerouslySetInnerHTML", re.compile(r"dangerouslySetInnerHTML")),
        ("innerHTML", re.compile(r"\.innerHTML\b")),
        ("outerHTML", re.compile(r"\.outerHTML\b")),
        ("document.write", re.compile(r"document\.write\b")),
        ("eval", re.compile(r"\beval\s*\(")),
        ("new_Function", re.compile(r"new\s+Function\b")),
        ("javascript_uri", re.compile(r"javascript:", re.IGNORECASE)),
        ("insertAdjacentHTML", re.compile(r"insertAdjacentHTML")),
        ("srcDoc", re.compile(r"\bsrcDoc\b")),
    ]
    hits: list[str] = []
    files = [
        p for p in FRONTEND_SRC.rglob("*")
        if p.is_file() and "__tests__" not in p.parts and p.suffix in {".ts", ".tsx", ".js", ".jsx", ".html"}
    ]
    for path in sorted(files):
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(REPO_ROOT).as_posix()
        for label, pat in patterns:
            for m in pat.finditer(text):
                line_no = text.count("\n", 0, m.start()) + 1
                hits.append(f"{rel}:{line_no} [{label}]")

    record(
        "XSS-STATIC",
        f"dangerous_sinks ({len(files)} files)",
        "PASS" if not hits else "FAIL",
        "0 hits" if not hits else "; ".join(hits[:10]),
        severity="" if not hits else "P0",
    )

    # Check AwsPanel.tsx consoleHref validation specifically
    aws_panel_text = (FRONTEND_SRC / "components" / "AwsPanel.tsx").read_text(encoding="utf-8")
    has_raw_console_url = "awsMeta?.console_url" in aws_panel_text and "https://" in aws_panel_text and "startsWith(\"https://\")" not in aws_panel_text
    if has_raw_console_url:
        record(
            "XSS-STATIC",
            "AwsPanel.tsx consoleHref protocol/region check",
            "WARN",
            "awsMeta?.console_url passed directly to <a href={consoleHref}> without https:// allowlist, and ARN region split(':')[3] is interpolated into hostname without regex validation",
            severity="P2",
            repro="Inspect frontend/src/components/AwsPanel.tsx:117-121 & 243",
        )
    else:
        record("XSS-STATIC", "AwsPanel.tsx consoleHref protocol/region check", "PASS", "validated")

    # Confirm PlaceCardsPreviewModal, WhyHerePanel, FloorPlan have no raw HTML injection or dynamic <style>
    for rel_name in (
        "components/PlaceCardsPreviewModal.tsx",
        "components/WhyHerePanel.tsx",
        "components/FloorPlan.tsx",
    ):
        txt = (FRONTEND_SRC / rel_name).read_text(encoding="utf-8")
        bad = [label for label, pat in patterns if pat.search(txt)]
        dyn_style = bool(re.search(r"<style>\{(?!FLOORPLAN_CSS\})", txt))
        ok = not bad and not dyn_style
        record(
            "XSS-STATIC",
            f"component_safe {rel_name}",
            "PASS" if ok else "FAIL",
            f"bad={bad} dyn_style={dyn_style}",
            severity="" if ok else "P0",
        )

    # 3b. Dynamic runtime test of csv.ts & csvImport.ts via esbuild + node
    esbuild_bin = FRONTEND_DIR / "node_modules" / ".bin" / ("esbuild.cmd" if os.name == "nt" else "esbuild")
    if not esbuild_bin.exists():
        record("CSV-RUNTIME", "esbuild_check", "FAIL", f"missing {esbuild_bin}", severity="P2")
        return

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        csv_bundle = tmp / "csv.mjs"
        imp_bundle = tmp / "csvImport.mjs"
        subprocess.run(
            [str(esbuild_bin), str(FRONTEND_SRC / "utils" / "csv.ts"), "--bundle", "--format=esm", f"--outfile={csv_bundle}"],
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            [str(esbuild_bin), str(FRONTEND_SRC / "utils" / "csvImport.ts"), "--bundle", "--format=esm", f"--outfile={imp_bundle}"],
            check=True,
            capture_output=True,
            text=True,
        )
        runner_js = f"""
import {{ buildSeatingCsv }} from {json.dumps(csv_bundle.as_uri())};
import {{ parseGuestsCsv }} from {json.dumps(imp_bundle.as_uri())};

const payloads = [
  {{ id: "G_EQ", name: "=cmd|'/C calc'!A0", family_id: "=1+1", expectedPrefix: "'" }},
  {{ id: "G_PLUS", name: "+SUM(1,1)", family_id: "+2", expectedPrefix: "'" }},
  {{ id: "G_MINUS", name: "-1+1", family_id: "-3", expectedPrefix: "'" }},
  {{ id: "G_AT", name: "@SUM(1,1)", family_id: "@foo", expectedPrefix: "'" }},
  {{ id: "G_TAB", name: "\\t=1+1", family_id: "F", expectedPrefix: "'" }},
  {{ id: "G_CR", name: "\\r=1+1", family_id: "F", expectedPrefix: "'" }},
  {{ id: "G_LEADSP", name: " =cmd|'/C calc'!A0", family_id: "F", expectedPrefix: "space" }},
  {{ id: "G_LEADNL", name: "\\n=cmd|'/C calc'!A0", family_id: "F", expectedPrefix: "nl" }},
  {{ id: "G_XSS", name: "<script>alert(1)</script><img src=x onerror=alert(1)>", family_id: "F_XSS", expectedPrefix: "raw" }},
  {{ id: "G_UNI", name: "आर्यन शर्मा 🎉 Zoë Ñañez أحمد", family_id: "F_UNI", expectedPrefix: "raw" }},
];

const tables = [{{ id: "T1", x: 9, y: 9, capacity: 20, accessible: true, near_aisle: true, warmth: 1.0, zone: "warm", label: "T1" }}];
const guests = payloads.map(p => ({{
  id: p.id, name: p.name, family_id: p.family_id, age: 40,
  is_elder: false, elder_priority: 0, wheelchair: false, side: "bride", diet: "veg", feud_ids: [],
}}));
const plan = {{
  flavor: "comfort", flavor_label: "Comfort-first", seed: 101,
  assignment: Object.fromEntries(guests.map(g => [g.id, "T1"])),
  reasons: {{ G_EQ: ["=1+1 reason", "+SUM(2,2)"] }},
  violations: [], hard_violations: 0,
  cost: {{ hard_cost: 0, soft_cost: 0, total_cost: 0 }},
  elapsed_sec: 0.1, iterations: 10, diff: null,
}};

const csvOut = buildSeatingCsv(guests, tables, plan, new Set());
const lines = csvOut.split(/\\r?\\n/);

// Also inspect individual escaped lines by generating 1-guest CSVs for precision
const cellResults = {{}};
for (const p of payloads) {{
  const one = buildSeatingCsv(guests.filter(g => g.id === p.id), tables, plan, new Set());
  const row = one.split("\\r\\n")[1] || "";
  cellResults[p.id] = row;
}}

// Runtime test of csvImport.ts
const importText = [
  "id,name,age,family,side,diet,wheelchair,needs,keep_apart",
  `G1,"=cmd|'/C calc'!A0",40,=1+1,bride,veg,no,notes,`,
  `G2,"<script>alert(1)</script><img src=x onerror=alert(1)>",35,F1,groom,jain,yes,elder,`,
  `G3,"Bad Neg",-5,F1,bride,veg,no,,`,
  `G4,"Bad High",150,F1,bride,veg,no,,`,
  `G1,"Dup Id",30,F1,bride,veg,no,,`,
].join("\\n");
const imp = parseGuestsCsv(importText, [], "en");

console.log(JSON.stringify({{ cellResults, impSummary: {{ valid: imp.guests.map(g => g.id), errors: imp.errors.map(e => ({{ row: e.row, field: e.field }})) }} }}));
"""
        runner_path = tmp / "run_csv.mjs"
        runner_path.write_text(runner_js, encoding="utf-8")
        proc = subprocess.run(["node", str(runner_path)], check=True, capture_output=True, text=True, encoding="utf-8")
        data = json.loads(proc.stdout.strip())
        cr = data["cellResults"]

        # Standard formula prefixes MUST be neutralized with leading single quote '
        for gid, needle in [
            ("G_EQ", "'=cmd"),
            ("G_PLUS", "'+SUM(1,1)"),
            ("G_MINUS", "'-1+1"),
            ("G_AT", "'@SUM(1,1)"),
            ("G_TAB", "'\t=1+1"),
            ("G_CR", "'\r=1+1"),
        ]:
            row = cr.get(gid, "")
            ok = needle in row
            record(
                "CSV-EXPORT",
                f"formula_escape_{gid}",
                "PASS" if ok else "FAIL",
                f"row={row[:90]!r}",
                severity="" if ok else "P1",
            )

        # Check G_EQ reason string starting with '='
        eq_row = cr.get("G_EQ", "")
        reason_ok = "'=1+1 reason" in eq_row
        record(
            "CSV-EXPORT",
            "formula_escape_reasons",
            "PASS" if reason_ok else "FAIL",
            f"eq_row={eq_row!r}",
            severity="" if reason_ok else "P2",
        )

        # Check leading space / leading newline bypasses in escapeCsvCell
        for gid, desc in [
            ("G_LEADSP", "leading space before '=' not neutralized with quote"),
            ("G_LEADNL", "leading newline before '=' not neutralized with quote"),
        ]:
            row = cr.get(gid, "")
            escaped = ("' =cmd" in row) if gid == "G_LEADSP" else ("'\n=cmd" in row)
            if escaped:
                record("CSV-EXPORT", f"formula_bypass_{gid}", "PASS", f"row={row[:80]!r}")
            else:
                record(
                    "CSV-EXPORT",
                    f"formula_bypass_{gid}",
                    "WARN",
                    f"{desc}; row={row[:80]!r}",
                    severity="P2",
                    repro="frontend/src/utils/csv.ts:5 regex /^[=+\\-@\\t\\r]/ does not match leading space or \\n",
                )

        # Check Unicode + XSS preserved cleanly (no stripping crash)
        imp_sum = data["impSummary"]
        imp_ok = imp_sum["valid"] == ["G1", "G2"] and len(imp_sum["errors"]) == 3
        record(
            "CSV-IMPORT",
            "validation_neg_age_150_dup_id",
            "PASS" if imp_ok else "FAIL",
            f"valid={imp_sum['valid']} errors={imp_sum['errors']}",
            severity="" if imp_ok else "P1",
        )

    # Also check template.yaml vs common.py CORS AllowHeaders parity
    tmpl = (BACKEND_DIR / "template.yaml").read_text(encoding="utf-8")
    if "AllowHeaders:" in tmpl and "X-Request-Id" not in tmpl.split("CorsConfiguration:")[1].split("DefaultRouteSettings:")[0]:
        record(
            "CONFIG-PARITY",
            "template.yaml CORS AllowHeaders",
            "WARN",
            "template.yaml AllowHeaders lists only [Content-Type] while common.py cors_headers allows Content-Type,X-Request-Id",
            severity="P2",
            repro="Compare backend/template.yaml:77-78 vs backend/lambdas/common.py:465",
        )


def print_summary() -> int:
    print("\n" + "=" * 78)
    print("ADVERSARIAL CHECK SUMMARY (S2)")
    print("=" * 78)
    counts = {"PASS": 0, "FAIL": 0, "WARN": 0}
    for r in results:
        counts[r.status] = counts.get(r.status, 0) + 1
    print(f"Total: {len(results)} | PASS: {counts['PASS']} | FAIL: {counts['FAIL']} | WARN: {counts['WARN']}")
    issues = [r for r in results if r.status in ("FAIL", "WARN")]
    if issues:
        print("\nFindings (FAIL / WARN):")
        for r in issues:
            print(f"  - [{r.status}] ({r.severity or 'info'}) {r.group} :: {r.name}: {r.detail}")
            if r.repro:
                print(f"      repro: {r.repro}")
    return 1 if counts["FAIL"] > 0 else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Standalone S2 adversarial QA check")
    parser.add_argument("--solver-case", default=None, help="Internal watchdog runner for a single solver case")
    args = parser.parse_args()

    if args.solver_case:
        out = _run_solver_case_in_process(args.solver_case)
        print(json.dumps(out))
        return 0

    run_api_tests()
    run_solver_tests()
    run_xss_and_csv_tests()
    return print_summary()


if __name__ == "__main__":
    raise SystemExit(main())
