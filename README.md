# Shaadi Seating Solver

An explainable, constraint-aware seating planner built for **Winter Hacks: WeMakeDevs x AWS Builder Center** — turning a chaotic 400-guest Indian winter wedding floor plan into a warm, accessible, feud-safe seating chart in seconds.

> **Version & deployment status:** Hardened release **v2 (`hardening` branch; rollback tag `v1-baseline`)** passes all **78/78 Python tests** (`90%` coverage), **15/15 Vitest**, **4/4 Playwright E2E**, **0 critical/serious/moderate axe-core**, and **0 security advisories**. Live AWS deployment (`ap-south-1`) and Amplify Hosting are pending human AWS credentials — see [HUMAN_TODO.md](HUMAN_TODO.md). No live URLs or ARNs are fabricated here.

---

## What & Why

Seating 400 guests for a North Indian winter wedding is a classic real-world optimization puzzle disguised as family diplomacy:

- **Elders need warmth** — patio heaters create scarce warm tables, while entrance doors and side windows create winter draughts.
- **Wheelchair guests need aisle access** — each wheelchair guest occupies 2 seat-equivalents (max 2 per accessible table along the central aisle).
- **Minors need guardians** — every child (`age < 18`) must sit with at least one adult guardian (`age >= 18`).
- **Feuding relatives must stay separated** — e.g., Chacha Ramesh Sharma (`G001`) and Mama Suresh Verma (`G003`), plus 4 other symmetric feud pairs across the guest list.
- **Printed place cards cannot be casually torn up** — when a late-RSVP family of 5 arrives, the planner must *repair* the existing chart while locking frozen guests and minimizing table moves.

Shaadi Seating Solver pairs a deterministic, pure-stdlib **adaptive simulated annealing solver** (zero external ML/LLM dependencies, zero hallucinated arithmetic) with a serverless **AWS Step Functions Express** fan-out pipeline and an interactive Indian-winter-wedding floor plan UI.

---

## Quick Highlights

- **Physics-based warmth heatmap:** Computes continuous floor warmth and per-table zones (`warm`, `neutral`, `draughty`) from enabled heaters, doors, and windows using `w / (1 + d^2)`, with non-color hatch/flame/snowflake glyphs (WCAG 1.4.1).
- **Explainable "Why here?" inspector:** Every guest receives deterministic, human-readable bullet points explaining their table's warmth zone, nearest heater/draught avoided, co-seated family count and `relation_note`, wheelchair aisle access, separated feud pair by name, minor guardian, dietary cluster stats, friend group, frozen-card lock, and move status.
- **3 distinct plan flavors in one solve:**
  - **Comfort-first:** Prioritizes placing elders in the warmest seats near patio heaters.
  - **Family-together:** Minimizes split families while keeping all hard rules intact.
  - **Fewest-changes:** Anchors to the current/draft chart to minimize card reprints during repair.
- **3-stage repair mode with FROZEN cards & causal ripple diff:** Zero-move cohesive insertion first, then minimal 1-hop / 2-hop non-frozen ejection chains, then bounded local polish. Lock printed cards (`Freeze / Printed Card`), add late-RSVP guests (`F_LATE_DEMO` of 5 or custom builder), and inspect the exact causal ripple diff (`+5 Added`, `4 Moved` coherently into warm `T28`, `0 Frozen Moved`).
- **Deterministic conflict explainer:** Toggle **Heater Off · Infeasible** to turn off `H1` & `H2`; the solver detects `14` hard violations (`0` non-draughty seats for `14` elders) and returns **2 structured conflicts** and **4 ranked concrete fixes** (including exact seat impacts and a one-click `Apply Fix: Turn Heaters On` recovery action). Top-ranked fixes are programmatically verified to restore feasibility (`hv = 0`).
- **Search, table inspector & print-ready view:** Instant guest search (`name`, ID, family, relation, diet, side, friend group) highlights matches on the SVG floor plan; clicking any table opens an occupancy/warmth/wheelchair inspector; `@media print` renders a crisp printable chart and table roster; CSV export neutralizes spreadsheet formula injection.
- **Hardened security & resilience:** Strict `ALLOWED_ORIGINS` CORS allowlist (never `*`), `256 KB` HTTP body cap, max `1000` guests, `validate_event_rules` rejecting duplicates/self-feuds/unknown tables/minor-only families with HTTP `400`, conditional DynamoDB writes (`attribute_not_exists`) with collision retry/`409`, HTTP `429` throttling mapping, end-to-end `request_id` structured logging, and sanitized Step Functions `FormatError` state.

---

## Honest Design Note: 420 Total Seats

Because wheelchair guests require an extra seat (`wheelchair_extra_seats = 1`, max 2 wheelchair guests per accessible table), capacity math requires more than 400 raw chairs:

| Category | Seat-equivalents |
| --- | ---: |
| Base guests | 400 |
| Wheelchair extra seats (`6 × 1`) | +6 |
| Baseline total required | **406** |
| Demo late RSVP family (`F_LATE_DEMO`) | +5 |
| Post-repair total required | **411** |

To keep feasibility mathematically honest, the 24m × 18m pavilion (`aisle_x` in `[10.5, 13.5]`) includes:
- **40 main tables** of 10 seats (`T01`–`T40`, 400 seats)
- **2 clearly labeled Reserve tables** of 10 seats (`T41 (Reserve)`, `T42 (Reserve)`, 20 seats)
- **Total capacity: 420 seats** (6 accessible aisle tables: `T09`, `T10`, `T21`, `T22`, `T33`, `T34` = 12 wheelchair slots).

---

## Architecture

```mermaid
flowchart LR
    UI["React + Vite UI (AWS Amplify Hosting)"] --> APIGW["HTTP API Gateway v2 (burst 10 / rate 5, strict CORS)"]
    APIGW --> API["API Lambda (Python 3.12, 512 MB, 29s)"]
    API -->|"StartSyncExecution"| SFN["Step Functions Express (CloudWatch Logs, 7-day retention)"]

    subgraph WF["SeatingStateMachine (EXPRESS)"]
        direction LR
        CM{"Choice: CheckMode"} -->|"default"| VS["ValidateSolve Lambda (512 MB, 18s)"]
        CM -->|"mode == repair"| VR["ValidateRepair Lambda (512 MB, 18s)"]
        VS --> MAP["Map: SolveMap (5 parallel seeds, INLINE)"]
        VR --> MAP
        MAP --> SW["SolveWorker Lambda (1769 MB, 9s budget, reserved concurrency 5)"]
        SW --> PB["PickBest Lambda (drops large payload, 18s)"]
        PB --> IF{"Choice: hv == 0?"}
        IF -->|"Yes"| SP["SavePlan Lambda (512 MB, 22s, conditional DDB write)"]
        IF -->|"No"| EC["ExplainConflict Lambda (512 MB, 18s)"]
        VS -.->|"Catch"| FE["FormatError -> HandleError"]
        VR -.->|"Catch"| FE
        MAP -.->|"Catch"| FE
        PB -.->|"Catch"| FE
        SP -.->|"Catch"| FE
        EC -.->|"Catch"| FE
    end

    SFN --> CM
    SP --> DDB[("DynamoDB Single-Table (PAY_PER_REQUEST, SSE)")]
    EC --> DDB
    API -.->|"Seed & GET /plan"| DDB
```

---

## Where Each AWS Service Fits

All AWS resources are defined as code in [`backend/template.yaml`](backend/template.yaml) and locked to **`ap-south-1` (Mumbai)**.

| AWS Service | Role in Shaadi Seating Solver | Key Configuration |
| --- | --- | --- |
| **AWS Amplify Hosting** | Builds and hosts the React/Vite static frontend | [`frontend/amplify.yml`](frontend/amplify.yml), `appRoot: frontend`, env var `VITE_API_URL` |
| **Amazon API Gateway (HTTP API v2)** | Throttled public API with strict `AllowedOrigins` CORS | `SeatingHttpApi`, `DefaultRouteSettings`: burst `10`, rate `5` req/s; `AllowedOrigins` (`CommaDelimitedList`, no `*`, `MaxAge: 600`); 4 routes (`POST /events/seed-demo`, `POST /solve`, `POST /repair`, `GET /plan/{eventId}`) |
| **AWS Lambda (Python 3.12, `x86_64`)** | Pure-stdlib API & workflow handlers (0-byte `requirements.txt`, no layers) | `ApiFunction` (512 MB / 29s), `ValidateFunction` (512 MB / 20s), `SolveWorkerFunction` (1769 MB / 25s / `ReservedConcurrentExecutions: 5` default, `9.0s` budget), `PickBestFunction` (512 MB / 20s), `SavePlanFunction` (512 MB / 25s), `ExplainConflictFunction` (512 MB / 20s) |
| **AWS Step Functions (Express)** | Synchronous fan-out orchestration for both solve and repair | `SeatingStateMachine` (`Type: EXPRESS`, `StartSyncExecution`), `SolveMap` (`INLINE`, `MaxConcurrency: 5`, propagates `request_id`), Task `TimeoutSeconds`, exponential-backoff `Retry`, `Catch` → sanitized `FormatError` → `HandleError` |
| **Amazon DynamoDB** | Single-table store (`PK`/`SK`) for events, tables, guests, plans, diffs, conflicts | `PAY_PER_REQUEST`, SSE enabled; keys `event#meta`, `table#<id>`, `guest#<id>`, `plan#<v>#meta` (conditional `attribute_not_exists` write), `plan#<v>#<flavor>` |
| **Amazon CloudWatch Logs** | Express workflow observability & structured JSON logs | `/aws/vendedlogs/states/${AWS::StackName}-seating-workflow`, 7-day retention, `Level: ALL`, `IncludeExecutionData: false`; secret-redacting JSON logger with `request_id` |
| **AWS SAM (IaC)** | Reproducible serverless deployment & teardown | `backend/template.yaml`, `scripts/stage_backend.py`, `scripts/deploy.sh`, `backend/samconfig.toml.example` |

---

## Verified Numbers & Benchmarks (v2 Hardened)

All figures below match [`HARDEN_LOG.md`](HARDEN_LOG.md) and the generated demo JSONs (`data/demo_baseline.json`, `data/demo_heater_off.json`).

### Demo Dataset Counts (`scripts/gen_data.py`, seed `42`)

- **Guests:** `400` (`110` families, `14` elders with `2` overlapping wheelchair, `6` wheelchair users, `25` minors, `5` symmetric feud pairs with `0` intra-family).
- **Tables:** `42` (`T01`–`T40` + `T41 (Reserve)` & `T42 (Reserve)` = `420` seats; `6` accessible aisle tables = `12` wheelchair slots).
- **Baseline (`demo-baseline`, H1 & H2 ON):** `4` warm (`T15`, `T21`, `T22`, `T28` = `40` seats), `19` neutral (`190` seats), `19` draughty (`190` seats) → `230` non-draughty seats.
- **Heaters off (`demo-heater-off`, H1 & H2 OFF):** `0` warm, `0` neutral, `42` draughty → `0` non-draughty seats (deficit `14`).
- **Late RSVP fixture (`F_LATE_DEMO`):** `5` guests (`G401`–`G405`: 2 adults, 1 elder age 74, 2 minors).

### Verification Highlights

| Check | Measured Result (v2 Hardened) |
| --- | --- |
| Unified Python suite (`pytest -v tests/ --cov=solver --cov=lambdas`) | **78/78 passed** (`94.78s`, `COVERAGE_CORE=sysmon`), **90% TOTAL coverage** (`4,993` stmts, `487` miss; `solver` 90%, `lambdas` 90%) |
| Solver speed (`comfort`, Py 3.12, 20 seeds) | **`10.24 → 4.82 ms/1000 moves`** standalone (**`-52.9%`**, `2.12×` faster) / **`5.17 ms/1k`** unified (`-49.5%`); mean wall **`0.666s → 0.157s`** (`4.24×` faster); `20/20` feasible on all 3 flavors |
| Solver flavors (`comfort` / `family` / `fewest_changes`) | `301.71` (`99.9954%` vs random, `52.29%` vs greedy, LB `43.79`) / `656.48` (`4.24 ms/1k` standalone, `0.138s`) / `706.72` (`3.11 ms/1k` standalone, `0.101s`); **0.00 golden delta vs v1** |
| Incremental delta fuzz (`10,000` moves, `45` frozen) | `max_cost_err = 3.725e-09`, `max_delta_err = 3.480e-09`, `max_hv_err = 0` |
| Hypothesis property tests | **30/30** deterministic examples PASS (`hv = 0`, `frozen_moved = 0`, seed determinism) |
| Scale matrix (`100/250/400/500` × table cap `8/10/12`) | **12/12 PASS**, all `hv = 0`, max wall `0.528s` unified (`0.655s` standalone, budget `9.0s`) |
| Repair mode (`40` frozen + `F_LATE_DEMO` `5`) | **15/15 runs** (5 seeds × 3 flavors): `hv = 0`, **`mv = 4`** (cohesive at warm **`T28`**), **`frz = 0`**, **`0.007–0.010s`** |
| T4 Conflict top-fix auto-apply | `heater_off`, `wc_shortage`, `cap_shortage` — **3/3** re-solve to **`hv = 0`** |
| IaC & Security scans | `sam validate --lint` **exit 0**, `cfn-lint` **exit 0**, `bandit -ll` **0 med/high**, `pip-audit` **0 vulns**, `npm audit` **0 vulns**, secret scans **0 hits** |
| Backend staged bundle (`backend/dist_src/`) | `20` files (`731.3 KB`), `0`-byte `requirements.txt` |
| Frontend Vitest + Testing Library | **15/15 passed** (`2/2` files, `3.36s` unified / `2.92s` standalone) |
| Frontend production bundle | `index-BVqzfLOS.js`: **`267,224 B` (`260.96 kB` raw / `78.31 kB` gzip)** ≤ `350 kB / 110 kB` |
| Playwright E2E (`1280×800` + `375×812`) | **4/4 passed** (`53.9s` unified / `52.5s` standalone): `added=+5`, `moved_count=4`, `frozen_moved_count=0`, CSV `405` rows, mobile `375/375`, Retry recovery |
| Accessibility (`@axe-core/playwright`, 5 screens) | **0 critical, 0 serious, 0 moderate** on every screen |

---

## How to Verify in 2 Minutes

Run the entire automated verification gate (Python tests + coverage, solver benchmark, staging, `sam validate --lint`, `cfn-lint`, `bandit`, TypeScript, Vitest, production build, and bundle budget):

```bash
# Standard local gate (Matrix #1-#9, #11-#12, #14 bundle)
bash scripts/test_all.sh

# Full local gate incl. online pip-audit + Playwright E2E + axe-core
bash scripts/test_all.sh --with-audit --with-e2e

# Makefile shortcuts
make test-all
make bench                                     # Runs scripts/benchmark_solver.py
make test-live API_URL=https://... ORIGIN=https://...   # Test #10 (<= 30 HTTP requests)
```

*(Uses `.venv-dev` automatically when present; `scripts/test_all.sh` ran end-to-end in `4m12s` with exit `0`.)*

---

## How to Run Locally

Prerequisites: Python 3.10+ (Python 3.12 recommended to match Lambda & SAM), Node.js 18+ / npm.

> **Why `python -m pytest -v`?** The repo has no root `pyproject.toml`/`conftest.py`, so running `python -m pytest -v` ensures `solver` is on `sys.path`.

### Windows PowerShell

```powershell
# 1. Run the full test suite (78 tests)
.\.venv-dev\Scripts\python.exe -m pytest -v tests/
# (or: python -m pytest -v)

# 2. (Optional) Regenerate deterministic demo JSONs
py -3.12 scripts/gen_data.py

# 3. Stage the pure-stdlib Lambda bundle into backend/dist_src/
py -3.12 scripts/stage_backend.py

# 4. Terminal 1 — Start the local API server
py -3.12 -m backend.lambdas.local_api --port 8787

# 5. Terminal 2 — Install dependencies & start the Vite dev server
cd frontend
npm install
npm run dev
```

### Bash (macOS / Linux / Git Bash)

```bash
# 1. Run the full test suite (78 tests)
python -m pytest -v

# 2. (Optional) Regenerate deterministic demo JSONs
python3.12 scripts/gen_data.py

# 3. Stage the pure-stdlib Lambda bundle into backend/dist_src/
python3.12 scripts/stage_backend.py

# 4. Terminal 1 — Start local API server
python3.12 -m backend.lambdas.local_api --port 8787

# 5. Terminal 2 — Start frontend dev server
cd frontend && npm install && npm run dev
```

Open the Vite URL printed in Terminal 2 (`http://localhost:5173`). The frontend auto-loads `demo-baseline` on mount from `VITE_API_URL` (default `http://127.0.0.1:8787`).

---

## Billing Alert Note (Set This Before Deploying)

Set an AWS Budgets alert **before** running `scripts/deploy.sh`:

1. Open **AWS Console → Billing and Cost Management → Budgets → Create budget**.
2. Create a **Zero spend budget** (alerts above `$0.01`) **or** a monthly **Cost budget** at **$5** or **$10** (80% & 100% email thresholds).
3. Enter your email address under **Email recipients** and save.

**Why this stack stays free-tier-friendly:** DynamoDB `PAY_PER_REQUEST`, zero NAT Gateways, zero always-on compute, HTTP API throttling (`burst: 10`, `rate: 5`), `SolveWorkerFunction` `ReservedConcurrentExecutions: 5`, and 7-day CloudWatch Log retention with `IncludeExecutionData: false`.

---

## Deploy to AWS (`ap-south-1`), Rollback & Teardown

Full checklist: [HUMAN_TODO.md](HUMAN_TODO.md).

```bash
# 1. Deploy backend (region strictly locked to ap-south-1; pass AMPLIFY_ORIGIN after step 2)
bash scripts/deploy.sh

# 2. Connect GitHub repo in AWS Amplify Hosting (frontend/amplify.yml, appRoot: frontend, env VITE_API_URL=<ApiUrl>)

# 3. Lock CORS to your live Amplify URL (AllowedOrigins no longer defaults to "*")
AMPLIFY_ORIGIN="https://<branch>.<app-id>.amplifyapp.com" bash scripts/deploy.sh

# 4. Run capped live smoke verification (<= 30 HTTP requests)
make test-live API_URL="<ApiUrl>" ORIGIN="<AmplifyUrl>" SFN_ARN="<StateMachineArn>"

# Rollback to v1 baseline if ever needed
git checkout v1-baseline && bash scripts/deploy.sh

# Teardown after judging
sam delete --stack-name shaadi-seating-solver --region ap-south-1
```

---

## Known Limitations

- **Live AWS deployment pending credentials:** `~/.aws` and `AWS*` env vars are absent in this environment, so live Test #10 (cold/warm timings, live CORS, throttling) is scripted in [`scripts/test_live.py`](scripts/test_live.py) rather than executed yet.
- **Optional mutation testing skipped:** `mutmut` on `solver/cost.py` (optional Test #15) was skipped; `cost.py` has `98%` coverage and passes a 10,000-move exact oracle fuzz (`max_hv_err = 0`).
- **Lighthouse CLI not installed:** Performance/accessibility were verified via `@axe-core/playwright` (`0` critical/serious/moderate across 5 screens) and the bundle budget check (`260.96 kB` raw / `78.31 kB` gzip).
- **`/repair` HTTP envelope wrapper:** `POST /repair` adds `mode`, `execution_arn`, and `request_id` around the frozen `schemas/repair_io.schema.json` `RepairResponse` subset so the v1 schema stays untouched.
- **Honest 420-seat demo venue:** 40 main tables of 10 + 2 labeled Reserve tables (`T41`, `T42`) accommodate `406` baseline / `411` post-repair seat-equivalents.
- **Deterministic SA budget:** Uses fixed/bounded iteration budgets plus an emergency `0.95 × per_flavor_budget_sec` wall-clock stop for strict cross-run seed reproducibility.
- **Local threading vs. real Lambda fan-out:** `local_api.py` runs 5 seeds in threads sharing Python's GIL (`~6.5–9s`); on AWS Lambda each seed runs in its own isolated `1769 MB` container.
- **Explicit CORS origin required on deploy:** `AllowedOrigins` no longer defaults to `*`; pass `AMPLIFY_ORIGIN=<AmplifyUrl>` when deploying for production Amplify Hosting.

---

## Repository Layout

```text
.
├── backend/
│   ├── lambdas/                     # API Gateway, Step Functions tasks, DynamoDB helpers, local_api.py
│   ├── statemachine/
│   │   └── seating_workflow.asl.json
│   ├── template.yaml                # AWS SAM template (ap-south-1)
│   └── samconfig.toml.example
├── data/
│   ├── demo_baseline.json           # 400 guests, 42 tables, H1 & H2 ON
│   └── demo_heater_off.json         # Identical venue/guests, H1 & H2 OFF (infeasible)
├── frontend/                        # React + Vite 7 + TypeScript UI, Vitest, Playwright/axe, amplify.yml
├── schemas/                         # Frozen JSON Schemas (v1 contract)
├── scripts/
│   ├── gen_data.py                  # Deterministic dataset generator (seed 42)
│   ├── benchmark_solver.py          # 20-seed & 12-cell scale benchmark
│   ├── stage_backend.py             # Pure-stdlib bundler -> backend/dist_src/
│   ├── deploy.sh                    # Locked ap-south-1 SAM deploy script
│   ├── test_all.sh                  # One-command local hardening gate
│   └── test_live.py                 # Capped (<= 30 req) live AWS smoke test
├── solver/                          # Pure-stdlib warmth, cost, anneal, explain, conflict engine
├── tests/                           # 78 pytest tests (incl. golden snapshot, hypothesis, moto, contract)
├── Makefile                         # test-all, test-live, stage, sam-validate, deploy, bench
├── HARDEN_LOG.md                    # Phase 2 hardening log & exact verified figures
├── FINAL_REPORT.md                  # v2 Hardened Final Report
├── AUTORUN_LOG.md                   # v1 baseline verification log
├── DEMO.md                          # Timed 3-minute demo video script
└── HUMAN_TODO.md                    # Human-only / credential-blocked deployment & submission checklist
```
