# Shaadi Seating Solver

An explainable, constraint-aware seating planner built for **Winter Hacks: WeMakeDevs x AWS Builder Center** — turning a chaotic 400-guest Indian winter wedding floor plan into a warm, accessible, feud-safe seating chart in seconds.

> **Deployment status:** Backend, Step Functions workflow, tests, staging, and frontend production build are complete and verified locally. Live AWS deployment (`ap-south-1`) and Amplify Hosting are pending human AWS credentials — see [HUMAN_TODO.md](HUMAN_TODO.md). No live URLs or ARNs are fabricated here.

---

## What & Why

Seating 400 guests for a North Indian winter wedding is a classic real-world optimization puzzle disguised as family diplomacy:

- **Elders need warmth** — patio heaters create scarce warm tables, while entrance doors and side windows create winter draughts.
- **Wheelchair guests need aisle access** — each wheelchair guest occupies 2 seat-equivalents (max 2 per accessible table along the central aisle).
- **Minors need guardians** — every child (`age < 18`) must sit with at least one adult guardian (`age >= 18`).
- **Feuding relatives must stay separated** — e.g., Chacha Ramesh Sharma (`G001`) and Mama Suresh Verma (`G003`), plus 4 other symmetric feud pairs across the guest list.
- **Printed place cards cannot be casually torn up** — when a late-RSVP family of 5 arrives, the planner must *repair* the existing chart while locking frozen guests and minimizing table moves.

Shaadi Seating Solver pairs a deterministic, pure-stdlib **simulated annealing solver** (zero external ML/LLM dependencies, zero hallucinated arithmetic) with a serverless **AWS Step Functions Express** fan-out pipeline and an interactive Indian-winter-wedding floor plan UI.

---

## Quick Highlights

- **Physics-based warmth heatmap:** Computes continuous floor warmth and per-table zones (`warm`, `neutral`, `draughty`) from enabled heaters, doors, and windows using `w / (1 + d^2)`.
- **Explainable "Why here?" inspector:** Every single guest receives deterministic, human-readable bullet points explaining their table's warmth zone, nearest heater/draught avoided, co-seated family count and `relation_note`, wheelchair aisle access, separated feud pair by name, minor guardian, dietary cluster stats, friend group, frozen-card lock, and move status.
- **3 distinct plan flavors in one solve:**
  - **Comfort-first:** Prioritizes placing elders in the warmest seats near patio heaters.
  - **Family-together:** Minimizes split families while keeping all hard rules intact.
  - **Fewest-changes:** Anchors to the current/draft chart to minimize card reprints during repair.
- **Repair mode with FROZEN cards & ripple diff:** Lock printed cards (`Freeze / Printed Card`), add late-RSVP guests (one-click demo family `F_LATE_DEMO` of 5 or custom builder), and inspect the exact ripple diff (`+added`, `moved`, `0` frozen moved).
- **Deterministic conflict explainer:** Toggle **Heater Off · Infeasible** to turn off `H1` & `H2`; the solver detects `14` hard violations (`0` non-draughty seats for `14` elders) and returns **2 structured conflicts** and **4 ranked concrete fixes** (including exact seat impacts and a one-click `Apply Fix: Turn Heaters On` recovery action).
- **Indian wedding realism:** 400 diverse guests across 110 families with `bride`/`groom`/`both` sides, `veg`/`jain`/`non_veg` dietary clusters, friend groups, 14 elders (2 overlapping wheelchair users), 6 wheelchair users, 25 minors, and 5 symmetric feud pairs (0 intra-family).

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
    UI["React + Vite UI (AWS Amplify Hosting)"] --> APIGW["HTTP API Gateway v2 (burst 10 / rate 5, CORS)"]
    APIGW --> API["API Lambda (Python 3.12, 512 MB, 29s)"]
    API -->|"StartSyncExecution"| SFN["Step Functions Express (CloudWatch Logs, 7-day retention)"]

    subgraph WF["SeatingStateMachine (EXPRESS)"]
        direction LR
        CM{"Choice: CheckMode"} -->|"default"| VS["ValidateSolve Lambda (512 MB)"]
        CM -->|"mode == repair"| VR["ValidateRepair Lambda (512 MB)"]
        VS --> MAP["Map: SolveMap (5 parallel seeds, INLINE)"]
        VR --> MAP
        MAP --> SW["SolveWorker Lambda (1769 MB, 9s budget, reserved concurrency 5)"]
        SW --> PB["PickBest Lambda (drops large payload)"]
        PB --> IF{"Choice: hv == 0?"}
        IF -->|"Yes"| SP["SavePlan Lambda (512 MB)"]
        IF -->|"No"| EC["ExplainConflict Lambda (512 MB)"]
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
| **Amazon API Gateway (HTTP API v2)** | Throttled public API with CORS for 4 routes + preflight | `SeatingHttpApi`, `DefaultRouteSettings`: burst `10`, rate `5` req/s; `POST /events/seed-demo`, `POST /solve`, `POST /repair`, `GET /plan/{eventId}`, `OPTIONS /{proxy+}` |
| **AWS Lambda (Python 3.12, `x86_64`)** | Pure-stdlib API & workflow handlers (0-byte `requirements.txt`, no layers) | `ApiFunction` (512 MB / 29s), `ValidateFunction` (512 MB / 20s), `SolveWorkerFunction` (1769 MB / 25s / `ReservedConcurrentExecutions: 5` default, `9.0s` solve budget), `PickBestFunction` (512 MB / 20s), `SavePlanFunction` (512 MB / 25s), `ExplainConflictFunction` (512 MB / 20s) |
| **AWS Step Functions (Express)** | Synchronous fan-out orchestration for both solve and repair | `SeatingStateMachine` (`Type: EXPRESS`, `StartSyncExecution`), `SolveMap` (`INLINE`, `MaxConcurrency: 5`), exponential-backoff `Retry` + `Catch` to `HandleError`, compact `table_indices` payloads |
| **Amazon DynamoDB** | Single-table store (`PK`/`SK`) for events, tables, guests, plans, diffs, conflicts | `PAY_PER_REQUEST`, SSE enabled; keys `event#meta`, `table#<id>`, `guest#<id>`, `plan#<v>#meta`, `plan#<v>#<flavor>` (split per flavor to stay well below 400 KB/item) |
| **Amazon CloudWatch Logs** | Express workflow observability & structured JSON logs | `/aws/vendedlogs/states/${AWS::StackName}-seating-workflow`, 7-day retention, `Level: ALL`, `IncludeExecutionData: false`; secret-redacting JSON logger in Lambdas |
| **AWS SAM (IaC)** | Reproducible serverless deployment & teardown | `backend/template.yaml`, `scripts/stage_backend.py`, `scripts/deploy.sh`, `backend/samconfig.toml.example` |

---

## Verified Numbers & Benchmarks

All figures below are copied directly from [`AUTORUN_LOG.md`](AUTORUN_LOG.md) and the generated demo JSONs (`data/demo_baseline.json`, `data/demo_heater_off.json`).

### Demo Dataset Counts (`scripts/gen_data.py`, seed `42`)

- **Guests:** `400` (`110` families, `14` elders with `2` overlapping wheelchair, `6` wheelchair users, `25` minors, `5` symmetric feud pairs with `0` intra-family).
- **Tables:** `42` (`T01`–`T40` + `T41 (Reserve)` & `T42 (Reserve)` = `420` seats; `6` accessible aisle tables = `12` wheelchair slots).
- **Warmth formula:** `warmth(t) = sum_enabled_heaters(w/(1+d^2)) - sum_enabled_doors_windows(w/(1+d^2))`, thresholds `warm >= 0.45`, `draughty <= -0.25`. (Fallback defaults: heater `10.0`, door `6.0`, window `3.5`; demo fixtures use explicit weights `H1`/`H2 = 8.0`, `D1`/`D2 = 10.0`, `W1`/`W2`/`W3 = 8.0`.)
- **Baseline (`demo-baseline`, H1 & H2 ON):** `4` warm (`T15`, `T21`, `T22`, `T28` = `40` seats), `19` neutral (`190` seats), `19` draughty (`190` seats) → `230` non-draughty seats.
- **Heaters off (`demo-heater-off`, H1 & H2 OFF):** `0` warm, `0` neutral, `42` draughty → `0` non-draughty seats (deficit `14`).
- **Late RSVP fixture (`F_LATE_DEMO`):** `5` guests (`G401`–`G405`: 2 adults, 1 elder age 74, 2 minors).

### Test Suite, Solver & Pipeline Verification

| Check | Measured Result |
| --- | --- |
| Full pytest suite (`python -m pytest -v`) | **30/30 passed** in `69.56s` (Python 3.10.11: 23 P1 tests + 7 `test_backend_handlers.py`) |
| P1 suite (at P1 milestone) | **23/23 passed** in `47.56s` (Python 3.10.11); Python 3.12.10 smoke **PASS** in `2.083s` with identical costs |
| Incremental delta fuzz (`5,500` moves, `40` frozen) | `max_cost_err = 0.000e+00`, `max_delta_err = 3.551e-09` |
| 5-seed determinism & budget (`<= 9.0s`/seed, `<= 3.0s`/flavor) | Py 3.10.11: `2.334s–2.479s` per seed; Py 3.12.10: `2.083s` (seed `101`); `hv = 0` on all 3 flavors × 5 seeds |
| Baseline soft costs (all 400 guests have non-empty reasons) | `comfort = 301.71`, `family = 656.48`, `fewest_changes = 706.72` |
| Repair (`40` frozen + `F_LATE_DEMO` `5`) | `hv = 0`, `frozen_moved = 0`; `fewest_changes` `moved_count = 0` (`0.537s`), `comfort`/`family` `moved_count = 4` (keeps late family together) |
| Conflict explainer (`demo-heater-off`) | `hv = 14`, `feasible = False`, `2` conflicts, `4` ranked concrete fixes (enable H1+H2, enable H2, portable heater near `T22`, relax `elder_draughty`) |
| Full `local_api.py` 5-seed pipeline | Solve `8.944s`, repair `8.019s`, heater-off `2.511s` |
| Backend staged bundle (`backend/dist_src/`) | `20` files (`659.4 KB`, `675,185 B`), `0`-byte `requirements.txt` |
| Frontend production build (`npx tsc --noEmit && npm run build`) | PASS in `2.23s` (`dist/assets/index-CzPxfg21.js` `255.86 kB` / `76.10 kB` gzip) |

### Payload Size Headroom

| Limit | Measured Size | % of Limit |
| --- | --- | ---: |
| Step Functions Express state (`262,144 B` / 256 KB) | P1 test (5-seed Map + compact meta): `59,403 B` | **22.7%** |
| Step Functions Express intermediates (`local_api`, solve) | `validate_out = 25,368 B` (9.7%), `seed_results = 22,410 B` (8.5%), `pick_best_out = 5,034 B` (1.9%) | **≤ 9.7%** |
| Step Functions Express intermediates (`local_api`, repair) | `validate_out = 38,516 B` (14.7%), `pick_best_out = 12,189 B` (4.6%) | **≤ 14.7%** |
| DynamoDB item (`409,600 B` / 400 KB) | P1 largest item: `86,941 B` | **21.2%** |
| DynamoDB items (`local_api`, solve) | `comfort = 76,195 B`, `family = 76,273 B`, `fewest_changes = 76,193 B` | **18.6%** |

---

## How to Run Locally

Prerequisites: Python 3.10+ (Python 3.12 recommended to match Lambda & SAM), Node.js 18+ / npm.

> **Why `python -m pytest -v`?** The repo has no root `pyproject.toml`/`conftest.py`, so running `python -m pytest -v` ensures `solver` is on `sys.path`.

### Windows PowerShell

```powershell
# 1. Run the full test suite (30 tests: solver, warmth, repair, conflicts, payloads, backend handlers)
python -m pytest -v

# 2. (Optional) Regenerate deterministic demo JSONs
py -3.12 scripts/gen_data.py

# 3. Stage the pure-stdlib Lambda bundle into backend/dist_src/
py -3.12 scripts/stage_backend.py

# 4. Terminal 1 — Start the local API server (runs the real validate -> 5-seed solve -> pick_best -> save/explain pipeline)
py -3.12 -m backend.lambdas.local_api --port 8787

# 5. Terminal 2 — Install dependencies & start the Vite dev server (defaults to http://127.0.0.1:8787 via frontend/.env.example)
cd frontend
npm install
npm run dev
```

*(In PowerShell 7+, you can chain `cd frontend && npm install && npm run dev`; in Windows PowerShell 5.1, use separate lines or `;`.)*

### Bash (macOS / Linux / Git Bash)

```bash
# 1. Run the full test suite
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

Open the Vite URL printed in Terminal 2 (typically `http://localhost:5173`). The frontend auto-loads `demo-baseline` on mount from `VITE_API_URL` (default `http://127.0.0.1:8787`).

---

## Billing Alert Note (Set This Before Deploying)

Set an AWS Budgets alert **before** running `scripts/deploy.sh`:

1. Sign in to the AWS Console and open **Billing and Cost Management → Budgets → Create budget**.
2. Choose **Use a template (simplified)** → **Zero spend budget** (or **Customize (advanced) → Cost budget**).
3. Create a monthly budget at **$5** (or **$10** ceiling) with alert thresholds at **80%** and **100%** of budgeted amount (and optionally a **Zero spend** budget that alerts above `$0.01`).
4. Enter your email address under **Email recipients** and save.

**Why this stack stays free-tier-friendly:**
- DynamoDB uses **`PAY_PER_REQUEST`** (no provisioned RCU/WCU).
- **No NAT Gateways**, no VPC-attached Lambdas, no load balancers, no EC2/ECS/RDS — zero always-on compute.
- API Gateway HTTP API v2 is throttled (`ThrottlingBurstLimit: 10`, `ThrottlingRateLimit: 5`).
- `SolveWorkerFunction` sets **`ReservedConcurrentExecutions: 5`** (parameter `SolveReservedConcurrency`, capped at `5` by default).
- Express Step Functions logs disable execution payloads (`IncludeExecutionData: false`) and expire after **7 days**.

---

## Deploy to AWS (`ap-south-1`)

Deployment is currently pending human AWS credentials and GitHub OAuth setup — follow the full step-by-step checklist in [HUMAN_TODO.md](HUMAN_TODO.md).

### 1. Backend (AWS SAM)

```bash
bash scripts/deploy.sh
```

`scripts/deploy.sh` locks region to **`ap-south-1`**, stages `backend/dist_src/`, checks `aws sts get-caller-identity`, runs `sam validate` and `sam build` (using local `python3.12` or Docker `--use-container`), deploys stack **`shaadi-seating-solver`**, and prints the CloudFormation outputs:

- `ApiUrl`
- `StateMachineArn`
- `TableName`
- `StateMachineLogGroupName`

### 2. Frontend (AWS Amplify Hosting)

1. Connect this GitHub repository in **AWS Amplify Hosting** (build spec [`frontend/amplify.yml`](frontend/amplify.yml) auto-sets `appRoot: frontend` and publishes `dist`).
2. Add environment variable **`VITE_API_URL`** set to the deployed **`ApiUrl`** output (no trailing slash).
3. Trigger a build and verify the deployed site against `ApiUrl`.
4. *(Recommended)* Re-deploy the backend with `ALLOWED_ORIGIN="<your-amplify-url>" bash scripts/deploy.sh` to lock down CORS.

### 3. Teardown

```bash
sam delete --stack-name shaadi-seating-solver --region ap-south-1
```

Then delete the Amplify app from the **AWS Amplify Console** (and optionally delete any SAM-managed S3 deployment artifact bucket created by `--resolve-s3`).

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
├── frontend/                        # React + Vite + TypeScript UI + amplify.yml
├── schemas/                         # Frozen JSON Schemas
├── scripts/
│   ├── gen_data.py                  # Deterministic dataset generator (seed 42)
│   ├── stage_backend.py             # Pure-stdlib bundler -> backend/dist_src/
│   └── deploy.sh                    # Locked ap-south-1 SAM deploy script
├── solver/                          # Pure-stdlib warmth, cost, anneal, explain, conflict engine
├── tests/                           # 30 pytest unit, fuzz, acceptance, payload, and backend tests
├── AUTORUN_LOG.md                   # Exact measured verification log
├── DEMO.md                          # Timed 3-minute demo video script
└── HUMAN_TODO.md                    # Human-only / credential-blocked deployment & submission checklist
```
