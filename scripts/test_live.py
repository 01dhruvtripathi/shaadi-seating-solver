"""Live AWS smoke verification script (Test #10) for Shaadi Seating Solver.

Pure Python stdlib only. Hard-capped at <= 30 HTTP requests total so it is
safe to run against free-tier / throttled API Gateway HTTP API deployments.

Example:
    python scripts/test_live.py \
      --api-url https://xxxxxxxx.execute-api.ap-south-1.amazonaws.com \
      --origin https://main.xxxx.amplifyapp.com \
      --sfn-arn arn:aws:states:ap-south-1:123456789012:stateMachine:... \
      --region ap-south-1
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

HARD_MAX_REQUESTS = 30
OVERSIZED_BYTES = 270 * 1024  # > 256 KB limit


class BudgetedHttpClient:
    """Thin urllib wrapper enforcing a strict total HTTP request budget."""

    def __init__(self, base_url: str, max_requests: int = HARD_MAX_REQUESTS, timeout: float = 35.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.max_requests = min(int(max_requests), HARD_MAX_REQUESTS)
        self.timeout = timeout
        self.count = 0

    def request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, str], str, float]:
        if self.count >= self.max_requests:
            raise RuntimeError(
                f"HTTP request cap reached ({self.count}/{self.max_requests}); aborting to stay under budget."
            )
        self.count += 1
        url = f"{self.base_url}{path}"
        req_headers = dict(headers or {})
        data: bytes | None = None
        if isinstance(body, bytes):
            data = body
            req_headers.setdefault("Content-Type", "application/json")
        elif body is not None:
            data = json.dumps(body).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")

        req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                elapsed = time.perf_counter() - t0
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                text = resp.read().decode("utf-8", errors="replace")
                return resp.status, resp_headers, text, elapsed
        except urllib.error.HTTPError as err:
            elapsed = time.perf_counter() - t0
            resp_headers = {k.lower(): v for k, v in err.headers.items()} if err.headers else {}
            text = err.read().decode("utf-8", errors="replace")
            return err.code, resp_headers, text, elapsed


def _parse_json(text: str, label: str) -> dict[str, Any]:
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"{label}: expected JSON response, got: {text[:240]!r}") from exc
    if not isinstance(parsed, dict):
        raise AssertionError(f"{label}: expected JSON object, got {type(parsed).__name__}")
    return parsed


def _assert_no_traceback(text: str, label: str) -> None:
    lowered = text.lower()
    if "traceback (most recent call last)" in lowered or 'file "/var/task' in lowered:
        raise AssertionError(f"{label}: leaked Python stack trace in response body")


def _pick_frozen_ids(guests: list[dict[str, Any]], limit: int = 40) -> list[str]:
    """Select up to `limit` guests including elders and minor-family guardians."""
    chosen: list[str] = []
    seen: set[str] = set()
    for g in guests:
        if g.get("is_elder") or int(g.get("age", 0)) >= 70:
            gid = str(g["id"])
            if gid not in seen:
                chosen.append(gid)
                seen.add(gid)
    for g in guests:
        if len(chosen) >= limit:
            break
        gid = str(g["id"])
        if gid not in seen:
            chosen.append(gid)
            seen.add(gid)
    return chosen[:limit]


def _check_sfn_metadata(sfn_arn: str, region: str) -> str:
    aws_bin = shutil.which("aws")
    if not aws_bin:
        return "SKIP (aws CLI not on PATH)"
    try:
        proc = subprocess.run(
            [
                aws_bin,
                "stepfunctions",
                "describe-state-machine",
                "--state-machine-arn",
                sfn_arn,
                "--region",
                region,
                "--query",
                "{status:status,type:type,logLevel:loggingConfiguration.level}",
                "--output",
                "json",
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except Exception as exc:
        return f"SKIP (describe-state-machine error: {exc})"
    if proc.returncode != 0:
        return "SKIP (credentials unavailable or describe denied)"
    info = json.loads(proc.stdout)
    return f"OK (status={info.get('status')}, type={info.get('type')}, logLevel={info.get('logLevel')})"


def run_checks(args: argparse.Namespace) -> int:
    if not args.api_url.startswith(("https://", "http://")):
        print("ERROR: --api-url must start with https:// or http://", file=sys.stderr)
        return 2
    if args.origin.strip() == "*":
        print("ERROR: --origin must be an explicit origin URL, not '*'", file=sys.stderr)
        return 2

    client = BudgetedHttpClient(args.api_url, max_requests=args.max_requests)
    results: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        results.append((name, ok, detail))
        status_tag = "PASS" if ok else "FAIL"
        print(f"[{status_tag}] {name}: {detail}")

    event_id = args.event_id
    heater_off_id = args.heater_off_event_id
    allowed_origin = args.origin.rstrip("/")
    disallowed_origin = args.disallowed_origin.rstrip("/")

    # 1. Seed baseline demo
    status, hdrs, body, elapsed = client.request(
        "POST",
        "/events/seed-demo",
        body={"scenario": "baseline", "event_id": event_id},
        headers={"Origin": allowed_origin},
    )
    _assert_no_traceback(body, "seed-baseline")
    ok = status == 200
    seed_data = _parse_json(body, "seed-baseline") if ok else {}
    guests = seed_data.get("guests") or []
    late_demo = seed_data.get("late_rsvp_demo") or []
    record(
        "POST /events/seed-demo (baseline)",
        ok and len(guests) == 400 and len(late_demo) > 0,
        f"HTTP {status}, {len(guests)} guests, {len(late_demo)} late_demo, {elapsed:.2f}s",
    )
    if not ok:
        return 1

    # 2-4. Solve x3 (cold + warm timings)
    solve_timings: list[float] = []
    last_solve: dict[str, Any] = {}
    for run_idx in range(1, 4):
        label = "cold" if run_idx == 1 else f"warm#{run_idx - 1}"
        status, hdrs, body, elapsed = client.request(
            "POST",
            "/solve",
            body={"event_id": event_id},
            headers={"Origin": allowed_origin},
        )
        _assert_no_traceback(body, f"solve-{label}")
        solve_timings.append(elapsed)
        data = _parse_json(body, f"solve-{label}") if status == 200 else {}
        last_solve = data
        plans = data.get("plans") or {}
        best_flavor = data.get("best_flavor")
        best_hv = (plans.get(best_flavor) or {}).get("hard_violations") if best_flavor else None
        ok_solve = (
            status == 200
            and data.get("feasible") is True
            and best_hv == 0
            and len(plans) == 3
            and elapsed < 29.0
        )
        record(
            f"POST /solve ({label})",
            ok_solve,
            f"HTTP {status}, v={data.get('version')}, best={best_flavor}, hv={best_hv}, {elapsed:.2f}s",
        )

    # 5. GET /plan/{event_id}
    encoded_id = urllib.parse.quote(event_id, safe="")
    status, hdrs, body, elapsed = client.request(
        "GET",
        f"/plan/{encoded_id}",
        headers={"Origin": allowed_origin},
    )
    _assert_no_traceback(body, "get-plan-v")
    get_data = _parse_json(body, "get-plan-v") if status == 200 else {}
    record(
        "GET /plan/{eventId} (baseline)",
        status == 200 and get_data.get("feasible") is True and len(get_data.get("guests") or []) == 400,
        f"HTTP {status}, latest_version={get_data.get('latest_version')}, {elapsed:.2f}s",
    )

    # 6. POST /repair with late_rsvp_demo + 40 frozen guests
    frozen_ids = _pick_frozen_ids(guests, limit=40)
    status, hdrs, body, elapsed = client.request(
        "POST",
        "/repair",
        body={
            "event_id": event_id,
            "base_version": last_solve.get("version"),
            "base_flavor": last_solve.get("best_flavor") or "comfort",
            "new_guests": late_demo,
            "frozen_ids": frozen_ids,
        },
        headers={"Origin": allowed_origin},
    )
    _assert_no_traceback(body, "repair")
    rep_data = _parse_json(body, "repair") if status == 200 else {}
    diff = rep_data.get("diff") or {}
    moved = diff.get("moved_count")
    frozen_moved = diff.get("frozen_moved_count")
    ok_rep = (
        status == 200
        and rep_data.get("feasible") is True
        and frozen_moved == 0
        and isinstance(moved, int)
        and moved <= 12
    )
    record(
        "POST /repair (late RSVP)",
        ok_rep,
        f"HTTP {status}, v={rep_data.get('version')}, moved={moved}, frozen_moved={frozen_moved}, {elapsed:.2f}s",
    )

    # 7. GET /plan/{event_id} after repair
    status, hdrs, body, elapsed = client.request(
        "GET",
        f"/plan/{encoded_id}",
        headers={"Origin": allowed_origin},
    )
    _assert_no_traceback(body, "get-plan-after-repair")
    rep_get = _parse_json(body, "get-plan-after-repair") if status == 200 else {}
    expected_guests = len(guests) + len(late_demo)
    record(
        "GET /plan/{eventId} (post-repair)",
        status == 200 and len(rep_get.get("guests") or []) == expected_guests,
        f"HTTP {status}, guests={len(rep_get.get('guests') or [])}/{expected_guests}, {elapsed:.2f}s",
    )

    # 8. Seed heater_off demo
    status, hdrs, body, elapsed = client.request(
        "POST",
        "/events/seed-demo",
        body={"scenario": "heater_off", "event_id": heater_off_id},
        headers={"Origin": allowed_origin},
    )
    _assert_no_traceback(body, "seed-heater-off")
    record(
        "POST /events/seed-demo (heater_off)",
        status == 200,
        f"HTTP {status}, {elapsed:.2f}s",
    )

    # 9. Solve heater_off -> infeasible with conflict fixes
    status, hdrs, body, elapsed = client.request(
        "POST",
        "/solve",
        body={"event_id": heater_off_id},
        headers={"Origin": allowed_origin},
    )
    _assert_no_traceback(body, "solve-heater-off")
    ho_data = _parse_json(body, "solve-heater-off") if status == 200 else {}
    conflict = ho_data.get("conflict") or {}
    fixes = conflict.get("fixes") or []
    record(
        "POST /solve (heater_off conflict)",
        status == 200 and ho_data.get("feasible") is False and len(fixes) >= 2,
        f"HTTP {status}, feasible={ho_data.get('feasible')}, fixes={len(fixes)}, {elapsed:.2f}s",
    )

    # 10. Bad input -> HTTP 400 (no traceback)
    status, hdrs, body, elapsed = client.request(
        "POST",
        "/solve",
        body={},
        headers={"Origin": allowed_origin},
    )
    _assert_no_traceback(body, "bad-input-400")
    record(
        "POST /solve (bad input)",
        status == 400,
        f"HTTP {status}, body={body[:120]!r}",
    )

    # 11. Oversized body (>256 KB) -> HTTP 400 (or 413 if gateway rejects before Lambda)
    pad = "x" * OVERSIZED_BYTES
    oversized = json.dumps({"event_id": event_id, "pad": pad}).encode("utf-8")
    status, hdrs, body, elapsed = client.request(
        "POST",
        "/solve",
        body=oversized,
        headers={"Origin": allowed_origin},
    )
    _assert_no_traceback(body, "oversized-body")
    record(
        f"POST /solve (oversized {len(oversized)} B)",
        status in (400, 413),
        f"HTTP {status}, body={body[:120]!r}",
    )

    # 12. CORS preflight: allowed origin
    status, hdrs, body, elapsed = client.request(
        "OPTIONS",
        "/solve",
        headers={
            "Origin": allowed_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    acao_allowed = hdrs.get("access-control-allow-origin")
    record(
        "OPTIONS /solve (allowed Origin)",
        status in (200, 204) and acao_allowed == allowed_origin and acao_allowed != "*",
        f"HTTP {status}, ACAO={acao_allowed!r}",
    )

    # 13. CORS preflight: disallowed origin
    status, hdrs, body, elapsed = client.request(
        "OPTIONS",
        "/solve",
        headers={
            "Origin": disallowed_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    acao_bad = hdrs.get("access-control-allow-origin")
    record(
        "OPTIONS /solve (disallowed Origin)",
        acao_bad is None or (acao_bad != "*" and acao_bad != disallowed_origin),
        f"HTTP {status}, ACAO={acao_bad!r}",
    )

    # Graceful 429 check note (intentionally does not flood live throttled endpoint).
    print(
        "[INFO] Graceful 429 check: NOT flooded against live API. "
        "Stage throttling is rate=5 req/s, burst=10 in backend/template.yaml; "
        "api_handler maps AWS ThrottlingException/TooManyRequestsException -> HTTP 429."
    )

    if args.sfn_arn:
        print(f"[INFO] Step Functions check ({args.region}): {_check_sfn_metadata(args.sfn_arn, args.region)}")

    if solve_timings:
        print(
            f"[INFO] Solve timings: cold={solve_timings[0]:.2f}s, "
            + ", ".join(f"warm#{i}={t:.2f}s" for i, t in enumerate(solve_timings[1:], start=1))
        )

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\nSummary: {passed}/{total} passed | HTTP requests used: {client.count}/{client.max_requests}")
    return 0 if passed == total else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Live AWS smoke checks for Shaadi Seating Solver (<= 30 HTTP requests).")
    parser.add_argument("--api-url", required=True, help="Deployed HTTP API base URL (ApiUrl stack output).")
    parser.add_argument("--origin", required=True, help="Allowed CORS origin (e.g. Amplify URL or http://localhost:4173).")
    parser.add_argument("--disallowed-origin", default="https://evil.example.com", help="Origin expected to be denied by CORS.")
    parser.add_argument("--sfn-arn", default="", help="Optional StateMachineArn output for metadata sanity check.")
    parser.add_argument("--region", default="ap-south-1", help="AWS region (default: ap-south-1).")
    parser.add_argument("--event-id", default="live-smoke-baseline", help="Event ID used for baseline/repair checks.")
    parser.add_argument("--heater-off-event-id", default="live-smoke-heater-off", help="Event ID used for conflict check.")
    parser.add_argument("--max-requests", type=int, default=HARD_MAX_REQUESTS, help="Hard HTTP request cap (max 30).")
    args = parser.parse_args()
    if args.max_requests > HARD_MAX_REQUESTS:
        print(f"ERROR: --max-requests cannot exceed {HARD_MAX_REQUESTS}.", file=sys.stderr)
        return 2
    return run_checks(args)


if __name__ == "__main__":
    raise SystemExit(main())
