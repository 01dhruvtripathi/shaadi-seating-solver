# Shaadi Seating Solver — Autorun Log

Started: 2026-12-19 20:50 IST (target: Sunday Dec 20, 22:00 IST real deadline).

## Environment Probe
- OS: Windows
- `python`: Python 3.10.11 (`pytest` 9.1.1 installed)
- `py -3.12`: Python 3.12.10 available (satisfies Amendment #3 for `sam build`!)
- `docker`: Docker 29.6.1 available
- `node`: v24.18.1, `npm`: 11.16.0
- `git`: 2.54.0.windows.1
- `winget`: available
- `aws` CLI: not found on PATH yet (will check/install in P2)
- `sam` CLI: not found on PATH yet (will check/install in P2)
- AWS credentials: no `~/.aws` dir and no `AWS*` environment variables present at startup (will re-check at P2; if still missing, apply BLOCKED rule and document exact steps in `HUMAN_TODO.md`)

## Assumptions
1. Physical venue: 24m x 18m pavilion, central accessible aisle at `x in [10.5, 13.5]`. 40 round tables of 10 seats arranged in clear columns flanking the aisle.
2. Warmth formula: `warmth(t) = sum_enabled_heaters(w/(1+d^2)) - sum_enabled_doors_windows(w/(1+d^2))`; defaults `heater=10.0`, `door=6.0`, `window=3.5`, `warm >= 0.45`, `draughty <= -0.25`.
3. Wheelchair guests use 2 seats total (`wheelchair_extra_seats = 1`), max 2 wheelchair guests per accessible table.
4. Minors (`age < 18`) require at least one adult guardian (`can_be_guardian == True`, `age >= 18`) at the same table.
5. `solve_budget_sec = 9.0` (3.0s per flavor across `comfort`, `family`, `fewest_changes`) per Solve Lambda (Amendment #1). Solve Lambda 1769 MB / 25s timeout; API Lambda 29s timeout; HTTP API stage throttling + reserved concurrency on Solve Lambda (Amendment #4); CloudWatch logging on Express state machine (Amendment #5).
6. Express Step Functions uses compact `table_indices: list[int]` arrays in `CompactPlanResult` to stay well under the 256 KB state limit. DynamoDB splits plans into `plan#<v>#meta` and `plan#<v>#<flavor>` items to stay well under 400 KB.
7. Python code kept compatible with both Python 3.10 and Python 3.12 (stdlib only, no layers).
8. `solver/models.py` and `schemas/*.schema.json` are FROZEN after the contract commit (Amendment #2).

## Phase Log
- **Contract Freeze**: PASS — `tests/test_schema_contract.py` 5/5 passed (Python 3.10.11, 0.12s); `py -3.12` import OK (`solve_budget_sec=9.0`). Contract (`solver/models.py`, `schemas/*.schema.json`) is now FROZEN.
