# Shaadi Seating Solver

An explainable, constraint-aware seating planner built for **Winter Hacks: WeMakeDevs x AWS Builder Center** — turning a chaotic 400-guest Indian winter wedding floor plan into a warm, accessible, feud-safe seating chart in seconds.

> **Version & deployment status:** Release **`v3-ux`** (`ux` branch; rollback tags **`v2-hardened`** and **`v1-baseline`**) passes **`86/86` Python tests** (`91%` coverage), **`34/34` Vitest** (incl. **`1,000/1,000`** Python↔TS rule-check parity), **`7/7` Playwright E2E**, **`14/14` axe-core screens** (`0` critical/serious/moderate), and **`0` security/audit findings**. Live AWS deployment (`ap-south-1`) and Amplify Hosting are pending human AWS credentials — see [HUMAN_TODO.md](HUMAN_TODO.md). No live URLs or ARNs are fabricated here.

---

## Brief Alignment Check

| Hackathon Prompt Requirement | How Shaadi Seating Solver Delivers |
| --- | --- |
| **Shaadi Seating Solver** | Exact product branding, warm maroon/marigold/ivory winter wedding UI, hero welcome flow. |
| **Seat 400 guests at a winter wedding** | `400` diverse guests (`110` families) in a 24m × 18m winter pavilion with heaters, cold doors, and windows (`420` seats incl. 2 labeled Reserve tables). |
| **Grandparents away from the draught** | Physics-based warmth model (`w / (1 + d^2)`); `14/14` elders seated at warm tables, draughty tables blocked as a hard rule. |
| **Space for wheelchairs** | `6/6` wheelchair users seated at accessible central-aisle tables (`2` seat-equivalents each, max `2`/table). |
| **Two uncles at separate tables** | `Ramesh Sharma (Chacha)` & `Suresh Verma (Mama)` plus `4` extra symmetric feud pairs (`0` intra-family), shown with dashed feud arcs. |
| **Same warm tables + last-minute family RSVP** | Scarce warm zone (`40` seats / `4` tables) + `Late RSVP` 3-stage repair (`+5 Added`, `4 Moved` coherently at warm `T28`, `0 Frozen Moved`) + `Preview who moves`. |
| **Built on AWS (`ap-south-1`)** | **Amplify Hosting · Step Functions (Express) · Lambda (Python 3.12)** + HTTP API Gateway v2, DynamoDB single-table, CloudWatch Logs, SAM IaC (badges visible in UI header & footer). |

---

## Quick Highlights (`v3-ux`)

- **First-run friendly flow (U1):** Non-blocking Welcome ribbon (`Try the demo wedding` / `Start with my guests`), 3-step **Setup Wizard**, 5-step skippable **Guided Tour**, contextual `?` help tooltips, and built-in **Play demo story** (5 timed pausable steps).
- **Plain-language Summary & English / हिंदी Toggle (U2):** Live summary card (`All {total} guests seated. {broken} rules broken...`), persisted EN/हिंदी toggle (**`256/256`** key parity; guest names & IDs never translated), zero developer jargon (`seats used`, `steps`, `Disruption cost`).
- **Bring Your Own Guests — No Code (U3):** **Import CSV** modal (RFC-4180 quotes, BOM, header auto-detection, template download, bad-row sample, plain-language row errors with fix hints, imports valid rows & reports skipped count) + **Guests & Rules** modal (add/edit/delete guests + visual **Keep apart** pair builder). Saves via additive **`POST /events`** to an unguessable shareable `?event=<shaadi-16-hex>` link.
- **Manual Editing, Drag-and-Drop & 20-Step Undo/Redo (U4):** Drag a guest onto any table or use click-to-move (`Move guest to another table`), instant **`0ms` client-side rule check** proven **`1,000/1,000` identical** to Python `solver/cost.py`, live updated `"Why here?"` reasons, `Ctrl+Z` / `Ctrl+Shift+Z` 20-step Undo/Redo, **`Re-solve around locked guests`** (`POST /solve` honors `frozen_ids` + `current_assignment`, **`0` locked moved**), and `alertdialog` Reset confirmations.
- **Warmth Heatmap, 3 Plan Flavors & Conflict Explainer:** Non-color flame/hatch/snowflake glyphs (WCAG 1.4.1), **`Comfort-first`**, **`Family-together`**, **`Fewest-changes`**, and **Heater Off · Infeasible** returning `14` vs `0` deficit + `4` ranked concrete fixes with one-click `Apply Fix: Turn Heaters On`.
- **Save, Resume, Share & Place Cards Preview (U5–U7):** Resume shared `?event=<id>` links on load, **Copy share link**, **Copy summary (WhatsApp)**, formula-safe **Export CSV**, on-screen **Place cards** preview modal (`42` tables) + print CSS, pan & pinch-zoom (`1×–3×`), mobile `375px` slide-up bottom sheet, and bottom-right toasts.
- **Hardened Security & Resilience:** Strict `ALLOWED_ORIGINS` CORS allowlist (never `*`), `256 KB` body limit, max `1000` guests, `validate_event_rules`, conditional DynamoDB writes (`attribute_not_exists`) with retry/`409`, HTTP `429` throttling mapping, end-to-end `request_id` structured logging, and sanitized Step Functions `FormatError` state.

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

To keep feasibility mathematically honest, the 24m × 18m pavilion (`aisle_x` in `[10.5, 13.5]`) includes **40 main tables** of 10 seats (`T01`–`T40`, 400 seats) + **2 clearly labeled Reserve tables** of 10 seats (`T41 (Reserve)`, `T42 (Reserve)`, 20 seats) = **420 seats total** (`6` accessible aisle tables: `T09`, `T10`, `T21`, `T22`, `T33`, `T34` = `12` wheelchair slots).

---

## Architecture

```mermaid
flowchart LR
    UI["React + Vite 7 UI (AWS Amplify Hosting)"] --> APIGW["HTTP API Gateway v2 (burst 10 / rate 5, strict CORS)"]
    APIGW --> API["API Lambda (Python 3.12, 512 MB, 29s)"]
    API -->|"POST /events, Seed & GET /plan"| DDB[("DynamoDB Single-Table (PAY_PER_REQUEST, SSE)")]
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
    SP --> DDB
    EC --> DDB
```

---

## Where Each AWS Service Fits (`ap-south-1`)

Defined as code in [`backend/template.yaml`](backend/template.yaml).

| AWS Service | Role | Key Configuration |
| --- | --- | --- |
| **AWS Amplify Hosting** | Builds & hosts React/Vite static app | [`frontend/amplify.yml`](frontend/amplify.yml), `appRoot: frontend`, env var `VITE_API_URL` |
| **Amazon API Gateway (HTTP API v2)** | Throttled public API + strict CORS | `burst: 10`, `rate: 5`, `AllowedOrigins` (`CommaDelimitedList`, no `*`, `MaxAge: 600`); **5 routes**: `POST /events`, `POST /events/seed-demo`, `POST /solve` (optional `frozen_ids` + `current_assignment`), `POST /repair`, `GET /plan/{eventId}` |
| **AWS Lambda (Python 3.12, `x86_64`)** | Pure-stdlib handlers (0-byte `requirements.txt`, no layers) | `ApiFunction` (512 MB/29s), `ValidateFunction` (512 MB/20s), `SolveWorkerFunction` (1769 MB/25s/`ReservedConcurrentExecutions: 5`, `9.0s` budget), `PickBestFunction` (512 MB/20s), `SavePlanFunction` (512 MB/25s), `ExplainConflictFunction` (512 MB/20s) |
| **AWS Step Functions (Express)** | Synchronous solve/repair fan-out | `StartSyncExecution`, `SolveMap` (`INLINE`, `MaxConcurrency: 5`, propagates `request_id`), `TimeoutSeconds`, exponential `Retry`, `Catch` → sanitized `FormatError` → `HandleError` |
| **Amazon DynamoDB** | Single-table store (`PK`/`SK`) | `PAY_PER_REQUEST`, SSE; `event#meta`, `table#<id>`, `guest#<id>`, `plan#<v>#meta` (conditional `attribute_not_exists`), `plan#<v>#<flavor>` |
| **Amazon CloudWatch Logs** | Observability & structured JSON logs | `/aws/vendedlogs/states/${AWS::StackName}-seating-workflow`, 7-day retention, `Level: ALL`, `IncludeExecutionData: false`; secret-redacting JSON logger with `request_id` |
| **AWS SAM (IaC)** | Reproducible deploy & teardown | `backend/template.yaml`, `scripts/stage_backend.py`, `scripts/deploy.sh`, `backend/samconfig.toml.example` |

---

## Verified Numbers (`v3-ux`)

All figures come from the unified gate run (`bash scripts/test_all.sh --with-audit --with-e2e`, **exit 0 in `5m0s`**) and [`UX_LOG.md`](UX_LOG.md). `solver/` and `tests/golden/` are untouched vs `v2-hardened` (0 diff).

| Check | Measured Result (`v3-ux`) |
| --- | --- |
| Python pytest suite (`pytest -v tests/ --cov=solver --cov=lambdas`) | **86/86 passed** (`108.55s`), **91% TOTAL coverage** (`5,192` stmts, `485` miss) |
| Solver benchmark (`scripts/benchmark_solver.py`, Py 3.12, 20 seeds) | `comfort`: **`10.24 → 4.59 ms/1k`** (**`-55.2%`, `2.23×`**), **`0.666s → 0.149s`**, `20/20` feasible (`301.71 / 656.48 / 706.72`); `family` `4.04 ms/1k` (`0.131s`); `fewest_changes` `2.95 ms/1k` (`0.096s`) |
| Scale matrix (`100/250/400/500` × `8/10/12`) & T3/T4 | **12/12** scale PASS (max `0.487s` ≤ `9.0s`); T3 repair **15/15** `hv=0, mv=4, frz=0, late=['T28']` (`0.007s`); T4 auto-apply **3/3** `hv=0` |
| Backend staging, IaC & security | `stage_backend.py`: 20 files (`754.9 KB`); `sam validate --lint` **exit 0**; `cfn-lint` **exit 0**; `bandit -ll` **OK**; `pip-audit` **0 vulns**; `npm audit` **0 vulns**; working-tree secret scan **CLEAN** |
| Frontend build & Vitest | `tsc --noEmit && vite build` (`2.24s`); Vitest **5/5 files, 34/34 passed** (`3.43s`) incl. **`1,000/1,000` Python↔TS rule parity** (0 mismatches, `85ms`) & **256/256** EN/HI key parity |
| Bundle budget (`node frontend/scripts/check_bundle.mjs`) | Entry `index-zEb5NJIw.js`: **`325.78 kB` raw / `97.48 kB` gzip** (`<= 400 kB / 110 kB`); 11 chunks total `427.92 kB` raw (`134.46 kB` gzip); largest lazy `19.35 kB` raw |
| Playwright E2E (`1280×800` + `375×812`) | **7/7 passed** (`1.6m`): CSV `405` rows, `moved_count=4`, `frozen_moved_count=0`, offline Retry, mobile `375/375` zero overflow |
| Accessibility (`@axe-core/playwright`) | **14/14 screens**: **0 critical / 0 serious / 0 moderate** |
| Browser usability testing (Round 1 → Round 2) | **9 planner tasks** tested; caught & fixed Task 6 lock-honor bug, stale banners/reasons, toast overlap, jargon, Place Cards preview, Hindi coverage; **Round 2: 6/6 re-checks PASS, 0 console/HTTP errors** |

---

## How to Verify in 2 Minutes

```bash
# Standard local gate (Python tests + coverage, benchmark, stage, SAM/cfn-lint, bandit, tsc, Vitest, build, bundle)
bash scripts/test_all.sh

# Full local gate incl. online pip-audit + Playwright E2E + axe-core (exit 0 in ~5m)
bash scripts/test_all.sh --with-audit --with-e2e

# Makefile shortcuts
make test-all
make bench
make test-live API_URL=https://... ORIGIN=https://...   # Test #10 (<= 30 HTTP requests)
```

---

## How to Run Locally

Prerequisites: Python 3.10+ (Python 3.12 recommended to match Lambda & SAM), Node.js 18+ / npm.

> **Why `python -m pytest -v`?** The repo has no root `pyproject.toml`/`conftest.py`, so running `python -m pytest -v` ensures `solver` is on `sys.path`.

### Windows PowerShell

```powershell
.\.venv-dev\Scripts\python.exe -m pytest -v tests/
py -3.12 scripts/gen_data.py
py -3.12 scripts/stage_backend.py

# Terminal 1 — Local API server
py -3.12 -m backend.lambdas.local_api --port 8787

# Terminal 2 — Vite dev server (connects to http://127.0.0.1:8787)
cd frontend
npm install
npm run dev
```

### Bash (macOS / Linux / Git Bash)

```bash
python -m pytest -v
python3.12 scripts/gen_data.py
python3.12 scripts/stage_backend.py

# Terminal 1
python3.12 -m backend.lambdas.local_api --port 8787

# Terminal 2
cd frontend && npm install && npm run dev
```

---

## Billing Alert Note (Set Before Deploying)

1. Open **AWS Console → Billing and Cost Management → Budgets → Create budget**.
2. Create a **Zero spend budget** (`>$0.01`) or a monthly **$5 / $10 Cost budget** (80% & 100% email alerts).
3. Confirm your email address before running `scripts/deploy.sh`.

Free-tier-friendly design: DynamoDB `PAY_PER_REQUEST`, zero NAT Gateways, zero always-on compute, HTTP API throttling (`10/5`), `SolveWorkerFunction` `ReservedConcurrentExecutions: 5`, and 7-day CloudWatch Log retention (`IncludeExecutionData: false`).

---

## Deploy to AWS (`ap-south-1`), Rollback & Teardown

Full checklist: [HUMAN_TODO.md](HUMAN_TODO.md).

```bash
bash scripts/deploy.sh                                                         # 1. Backend (ap-south-1)
# 2. Deploy frontend on AWS Amplify Hosting (appRoot: frontend, env VITE_API_URL=<ApiUrl>)
AMPLIFY_ORIGIN="https://<branch>.<app-id>.amplifyapp.com" bash scripts/deploy.sh # 3. Lock strict CORS
make test-live API_URL="<ApiUrl>" ORIGIN="<AmplifyUrl>" SFN_ARN="<StateMachineArn>" # 4. <= 30 req smoke test

# Rollback tags (if ever needed)
git checkout v2-hardened && bash scripts/deploy.sh
git checkout v1-baseline && bash scripts/deploy.sh

# Teardown after judging ends
sam delete --stack-name shaadi-seating-solver --region ap-south-1
```

---

## Known Limitations

- **Live AWS deployment pending credentials:** `~/.aws` and `AWS*` env vars are absent locally, so live Test #10 is scripted in [`scripts/test_live.py`](scripts/test_live.py) (`<= 30` requests).
- **Shareable `?event=<id>` links have no authentication:** Events use unguessable `shaadi-<16-hex>` IDs (`secrets.token_hex(8)`) for convenience — **do not store sensitive PII beyond demo/planning data** (no Cognito/auth in hackathon scope).
- **Minor untranslated sub-labels in Hindi mode:** Header, toolbar, summary, KPIs, flavor tabs, and modals translate cleanly (`256/256` keys), while a few sub-elements inside `WhyHerePanel` and `FloorPlan` remain English.
- **Lazy-split bundle accounting:** Initial entry chunk is **`325.78 kB` raw / `97.48 kB` gzip** (`<= 400 kB / 110 kB`); total across all `11` lazy-split JS chunks is `427.92 kB` raw (`134.46 kB` gzip).
- **Lighthouse CLI not installed:** Verified instead via `@axe-core/playwright` (`14/14` screens `0/0/0` crit/ser/mod) and bundle budget checks.
- **Optional mutation testing skipped:** `mutmut` on `solver/cost.py` (Test #15) was skipped; `cost.py` has `98%` coverage + 10k-move exact oracle fuzz.
- **`/repair` HTTP envelope wrapper:** Adds `mode`, `execution_arn`, `request_id` around the frozen `schemas/repair_io.schema.json` subset.
- **Local threading vs. Lambda fan-out:** `local_api.py` shares Python's GIL across 5 threads; AWS Lambda isolates each seed in a `1769 MB` container.
- **Explicit CORS origin required:** `AllowedOrigins` never defaults to `*`; pass `AMPLIFY_ORIGIN=<AmplifyUrl>` on redeploy.
- **420-seat demo venue:** 40 main tables + 2 labeled Reserve tables (`T41`, `T42`) honestly fit `406` baseline / `411` post-repair seat-equivalents.
