"""Local stdlib HTTP server mirroring API Gateway + Express Step Functions + DynamoDB.

Runs the REAL validate -> 5-seed solve_worker -> pick_best -> save_plan | explain_conflict
pipeline against InMemoryTable with ZERO AWS credentials or boto3 required.

Usage:
    python -m lambdas.local_api --port 8787
or from repo root:
    python backend/lambdas/local_api.py --port 8787
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

# Ensure repo root and backend/ are importable when invoked directly as a script.
_HERE = Path(__file__).resolve()
_BACKEND_DIR = _HERE.parent.parent
_REPO_ROOT = _BACKEND_DIR.parent
for _p in (str(_REPO_ROOT), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lambdas import api_handler, explain_conflict, pick_best, save_plan, solve_worker, validate
from lambdas.common import (
    ApiError,
    InMemoryTable,
    MAX_HTTP_BODY_BYTES,
    json_byte_size,
    log_json,
)

LOCAL_STATE_MACHINE_ARN = "arn:aws:states:ap-south-1:000000000000:stateMachine:shaadi-local"


class _LocalContext:
    def __init__(self, request_id: str) -> None:
        self.aws_request_id = request_id


class LocalStateMachine:
    """In-process Express Step Functions runner matching seating_workflow.asl.json."""

    def __init__(self, table: InMemoryTable, *, parallel: bool = True) -> None:
        self.table = table
        self.parallel = parallel
        self.last_payload_bytes: dict[str, int] = {}

    def start_sync_execution(
        self,
        *,
        stateMachineArn: str,
        name: str,
        input: str,
    ) -> dict[str, Any]:
        exec_arn = f"{stateMachineArn.replace(':stateMachine:', ':express:')}:{name}"
        request_id = name[-12:] if len(name) >= 12 else uuid.uuid4().hex[:12]
        raw_req_id: str | None = None
        try:
            raw_input = json.loads(input) if isinstance(input, str) else dict(input)
            raw_req_id = raw_input.get("request_id")
            if raw_req_id:
                request_id = str(raw_req_id)
            ctx = _LocalContext(request_id)
            raw_input["execution_arn"] = exec_arn
            raw_input["request_id"] = request_id
            in_bytes = json_byte_size(raw_input)

            # 1. CheckMode -> ValidateSolve / ValidateRepair
            validated = validate.handler(raw_input, context=ctx, table=self.table)
            val_bytes = json_byte_size({"validated": validated})

            # 2. SolveMap (MaxConcurrency: 5)
            seeds: list[int] = validated["seeds"]
            request_id = validated["meta"]["request_id"]
            map_items = [
                {
                    "mode": validated["mode"],
                    "event_id": validated["event_id"],
                    "request_id": request_id,
                    "seed": seed,
                    "solve_budget_sec": validated["solve_budget_sec"],
                    "venue": validated["venue"],
                    "tables": validated["tables"],
                    "guests": validated["guests"],
                    "config": validated["config"],
                    "current_assignment": validated["current_assignment"],
                    "frozen_ids": validated["frozen_ids"],
                    "move_penalty": validated["move_penalty"],
                }
                for seed in seeds
            ]
            max_item_bytes = max((json_byte_size(it) for it in map_items), default=0)

            if self.parallel and len(map_items) > 1:
                workers = min(5, len(map_items))
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    seed_results = list(
                        pool.map(lambda it: solve_worker.handler(it, context=ctx), map_items)
                    )
            else:
                seed_results = [solve_worker.handler(it, context=ctx) for it in map_items]

            sr_bytes = json_byte_size(seed_results)

            # 3. PickBest (drops heavy problem payload per ASL Parameters)
            pick_in = {
                "event_id": validated["event_id"],
                "mode": validated["mode"],
                "seeds": validated["seeds"],
                "meta": validated["meta"],
                "seed_results": seed_results,
            }
            pick_in_bytes = json_byte_size(pick_in)
            picked = pick_best.handler(pick_in, context=ctx)
            pick_out_bytes = json_byte_size(picked)

            # 4. IsFeasible -> SavePlan | ExplainConflict
            if picked["hard_violations"] == 0:
                final_out = save_plan.handler(picked, context=ctx, table=self.table)
            else:
                final_out = explain_conflict.handler(picked, context=ctx, table=self.table)
            final_bytes = json_byte_size(final_out)

            self.last_payload_bytes = {
                "execution_input": in_bytes,
                "validate_out": val_bytes,
                "map_item_max": max_item_bytes,
                "seed_results": sr_bytes,
                "pick_best_in": pick_in_bytes,
                "pick_best_out": pick_out_bytes,
                "final_out": final_bytes,
            }

            return {
                "executionArn": exec_arn,
                "status": "SUCCEEDED",
                "output": json.dumps(final_out, separators=(",", ":")),
            }
        except ApiError as exc:
            return {
                "executionArn": exec_arn,
                "status": "FAILED",
                "error": exc.code,
                "cause": exc.message,
            }
        except Exception as exc:
            log_json(
                "ERROR",
                "LocalStateMachine execution failed",
                request_id=request_id,
                fn="local_api",
                extra={"exc_type": type(exc).__name__, "detail": str(exc)[:300]},
            )
            return {
                "executionArn": exec_arn,
                "status": "FAILED",
                "error": type(exc).__name__,
                "cause": str(exc)[:400],
            }


def create_server(
    host: str = "127.0.0.1",
    port: int = 8787,
    *,
    seed_baseline: bool = True,
) -> ThreadingHTTPServer:
    """Create configured ThreadingHTTPServer wired to InMemoryTable + LocalStateMachine."""
    table = InMemoryTable()
    sfn = LocalStateMachine(table, parallel=True)

    if seed_baseline:
        api_handler.handler(
            {
                "requestContext": {"http": {"method": "POST"}},
                "rawPath": "/events/seed-demo",
                "body": json.dumps({"scenario": "baseline"}),
            },
            table=table,
            sfn_client=sfn,
            state_machine_arn=LOCAL_STATE_MACHINE_ARN,
        )

    class _Handler(BaseHTTPRequestHandler):
        def _dispatch(self) -> None:
            parsed = urlsplit(self.path)
            qs = {k: v[0] for k, v in parse_qs(parsed.query).items() if v}
            raw_cl = self.headers.get("Content-Length")
            try:
                content_len = int(raw_cl) if raw_cl not in (None, "") else 0
            except ValueError:
                content_len = -1
            if content_len < 0:
                body_bytes = json.dumps(
                    {
                        "error": "Invalid Content-Length header",
                        "code": "BAD_REQUEST",
                        "message": "Invalid Content-Length header",
                        "request_id": uuid.uuid4().hex[:12],
                    },
                    separators=(",", ":"),
                ).encode("utf-8")
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body_bytes)))
                self.end_headers()
                self.wfile.write(body_bytes)
                return

            max_read = MAX_HTTP_BODY_BYTES + 1024
            if content_len > max_read:
                raw_body = "x" * (MAX_HTTP_BODY_BYTES + 1)
                self.rfile.read(min(content_len, 4096))
            elif content_len > 0:
                raw_body = self.rfile.read(content_len).decode("utf-8", errors="replace")
            else:
                raw_body = ""

            event = {
                "requestContext": {
                    "http": {"method": self.command},
                    "requestId": uuid.uuid4().hex[:12],
                },
                "rawPath": parsed.path,
                "queryStringParameters": qs or None,
                "headers": {k.lower(): v for k, v in self.headers.items()},
                "body": raw_body,
                "isBase64Encoded": False,
            }
            resp = api_handler.handler(
                event,
                table=table,
                sfn_client=sfn,
                state_machine_arn=LOCAL_STATE_MACHINE_ARN,
            )
            status = int(resp.get("statusCode", 500))
            body_bytes = str(resp.get("body", "{}")).encode("utf-8")
            self.send_response(status)
            for k, v in (resp.get("headers") or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(body_bytes)))
            self.end_headers()
            self.wfile.write(body_bytes)

        def do_OPTIONS(self) -> None:  # noqa: N802
            self._dispatch()

        def do_GET(self) -> None:  # noqa: N802
            self._dispatch()

        def do_POST(self) -> None:  # noqa: N802
            self._dispatch()

        def log_message(self, format: str, *args: Any) -> None:
            log_json(
                "INFO",
                "local_api request",
                fn="local_api",
                extra={"detail": format % args},
            )

    return ThreadingHTTPServer((host, port), _Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Local Shaadi Seating Solver API server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8787, help="Port (default: 8787)")
    parser.add_argument("--no-seed", action="store_true", help="Do not pre-seed demo-baseline")
    args = parser.parse_args()

    server = create_server(args.host, args.port, seed_baseline=not args.no_seed)
    log_json(
        "INFO",
        f"Listening on http://{args.host}:{args.port}",
        fn="local_api",
        extra={"host": args.host, "port": args.port, "seeded_baseline": not args.no_seed},
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
