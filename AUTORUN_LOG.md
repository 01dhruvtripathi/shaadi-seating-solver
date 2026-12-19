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
- **Contract Freeze**: PASS — `tests/test_schema_contract.py` 5/5 passed (Python 3.10.11, 0.12s); `py -3.12` import OK (`solve_budget_sec=9.0`). Contract (`solver/models.py`, `schemas/*.schema.json`) is now FROZEN. Commit: `348f3dc`.
- **P1 (Solver, Demo Data, Pytest)**: PASS — 23/23 tests green (`python -m pytest -v`, 47.56s on Py 3.10.11; `py -3.12` smoke PASS in 2.083s with identical costs).
  - Baseline (`data/demo_baseline.json`): 400 guests, 110 families, 14 elders (2 overlap WC), 6 wheelchairs, 25 minors, 5 symmetric feud pairs (0 intra-family), 42 tables (T01..T40 + T41/T42 reserve = 420 seats, mathematically required since 400 guests + 6 WC extra seats = 406, +5 late RSVP = 411). Zones: 4 warm (40 seats), 19 neutral (190), 19 draughty (190).
  - Heater-off (`data/demo_heater_off.json`): H1 & H2 disabled -> 0 warm, 0 neutral, 42 draughty (deficit 14).
  - Incremental delta fuzz (5,500 moves w/ 40 frozen): `max_cost_err=0.000e+00`, `max_delta_err=3.551e-09`.
  - 5-seed determinism & budget (`<=9.0s`/seed, `<=3.0s`/flavor): Py 3.10.11 `2.334s–2.479s` per seed; Py 3.12.10 `2.083s` (seed 101). All 3 flavors `hv=0` on all 5 seeds; soft costs: comfort `301.71`, family `656.48`, fewest_changes `706.72`; all 400 guests have non-empty reasons.
  - Repair (40 frozen + `F_LATE_DEMO` 5): `hv=0`, `frozen_moved=0`, `fewest_changes` `moved_count=0` (`0.537s`), `comfort`/`family` `moved_count=4` (keeps late family together).
  - Conflict explainer (`heater_off`): `hv=14`, `feasible=False`, 2 conflicts, 4 ranked concrete fixes (incl. enable H1+H2, enable H2, portable heater near T22, relax elder_draughty).
  - Payload sizes: SFN Express Map + compact meta `59,403 B / 262,144 B` (22.7%); DynamoDB largest item `86,941 B / 409,600 B` (21.2%).
- **P2 (AWS SAM Backend)**: in progress...
