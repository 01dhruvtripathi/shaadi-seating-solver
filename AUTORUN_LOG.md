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
- **P2 (AWS SAM Backend)**: CODE & LOCAL VERIFICATION PASS; **LIVE AWS DEPLOY BLOCKED** (no `~/.aws` directory and no `AWS*` env vars on this machine; `sam` CLI install `Amazon.SAM-CLI 1.175.0` running via winget in background).
  - Full pytest suite (`python -m pytest -v tests/`, Py 3.10.11): **30/30 passed in 69.56s** (`test_backend_handlers.py` 7/7 + 23 P1 tests).
  - Staging (`py -3.12 scripts/stage_backend.py`): 20 files (659.4 KB, 675,185 B) into `backend/dist_src/`, 0-byte `requirements.txt`.
  - ASL JSONPaths verified against real `dist_src` handlers on Python 3.12: solve (`hv=0`, `comfort`, `v=1`), heater-off (`hv=14`, `fixes=4`), repair (`mode=repair`, `frozen_ids` intact).
  - Measured Express SFN intermediate payloads (< 262,144 B): solve `validate_out=25,368 B` (9.7%), `seed_results=22,410 B` (8.5%), `pick_best_out=5,034 B` (1.9%); repair `validate_out=38,516 B` (14.7%), `pick_best_out=12,189 B` (4.6%).
  - Measured DynamoDB items (< 409,600 B): `comfort=76,195 B`, `family=76,273 B`, `fewest_changes=76,193 B` (18.6%).
  - Live `local_api.py` runs identical `api_handler` -> `validate` -> 5-seed `solve_worker` -> `pick_best` -> `save_plan` | `explain_conflict` pipeline over `InMemoryTable` (8.944s solve, 8.019s repair, 2.511s heater-off).
  - Blocked items moved to `HUMAN_TODO.md`: configure AWS profile (`ap-south-1`), run `scripts/deploy.sh`, verify live `curl` + `aws stepfunctions start-sync-execution`.
- **P3 (Frontend Local Build & Browser QA)**: PASS locally; **Amplify deploy BLOCKED** (needs GitHub OAuth + AWS account, documented in `HUMAN_TODO.md`).
  - `npx tsc --noEmit && npm run build`: exit 0 (`2.23s`).
  - First browser QA (`1440x900`, `768x1024`, `390x844`): **8/8 flows PASS**, 0 console errors, 0 HTTP errors; surfaced 6 UX polish items.
- **SAM CLI Local Verification**: Installed official `Amazon.SAM-CLI 1.175.0` via `winget`.
  - `sam validate --lint --template-file backend/template.yaml --region ap-south-1`: **PASS** (exit 0, valid SAM template).
  - `sam build --template-file backend/template.yaml` (native `Python 3.12.10`, zero Docker/layers): **Build Succeeded** (`backend/.aws-sam/build`).
- **P4 (Polish & Local E2E Re-Verification)**: PASS locally; live AWS repair/conflict E2E blocked pending AWS creds (`HUMAN_TODO.md`).
  - Fixed all 6 browser QA polish items: removed duplicate FloorPlan header, moved pre-solve/offline-heater strip above SVG (cleared `D1`), dynamic heater-off pre-solve copy, live top banner guest count (`400 -> 405`), sticky Late RSVP modal footer above fold, real guest names in `solver/explain.py` `"Why here?"` (`"With 3 family members (near Nitin Vyas, Kalpana Vyas)"`).
  - Post-edit rebuild + verification: `tsc --noEmit && vite build` PASS (`2.15s`, `index-Ab1oKvu7.js` `256.59 kB / 76.21 kB gzip`); `stage_backend.py` PASS (`20 files, 659.7 KB`); `python -m pytest -v tests/` **30/30 passed in 69.93s**; secret scan **CLEAN**; browser re-check **5/5 PASS**, 0 console/network errors.
- **P5 (Docs, Secret Scan, Final Report)**: PASS — `README.md`, `DEMO.md`, `HUMAN_TODO.md`, and `FINAL_REPORT.md` complete.
