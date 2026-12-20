# Performance Check Log — Shaadi Seating Solver (`perf` → `v5-live-perf`)

**Started:** `2026-12-20 10:21:30 +05:30` · **Finished:** `2026-12-20 10:25:00 +05:30` (budget: 90 min, elapsed: ~3.5 min)  
**Branch:** `perf` (created from `master` at `361b749`; note `v5-live-deployed^{commit}` = `bc57193`, diff `v5-live-deployed..master` is docs/video only — `0` code/infra changes)  
**Decision:** **NO code or infra change needed** (Step 3 rule met: worst observed total **`6.35 s <= 20 s`**, all warm totals **`2.39–3.59 s <= 12 s`**; full 5-seed parallel UI call **`2.91 s`** even with 3 cold `SolveWorker` containers).  
**Live API requests used:** **`6 / 20`** (`5` spaced 1-seed + `1` full 5-seed) · **Deploys used:** **`0 / 3`**

---

## STEP 1: PREFLIGHT (`10:21:30 +05:30`)

- **STS (`aws sts get-caller-identity`):** Account **`****3818`**, `assumed-role/AccountFullAccessRole/...`, Region **`ap-south-1`**, valid/not expired.
- **Stack (`shaadi-seating-solver`):** **`CREATE_COMPLETE`**
- **Current Parameters (unchanged):**
  - `AllowedOrigins = http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173,https://main.d2q3i7xzaymsbe.amplifyapp.com`
  - `StageName = $default`
  - `EnableWarmer = true`
  - `SolveReservedConcurrency = 0` *(account Lambda quota: `ConcurrentExecutions=10`, `Unreserved=10`)*
- **Outputs:**
  - `ApiUrl = https://m6olxubk19.execute-api.ap-south-1.amazonaws.com`
  - `HealthUrl = https://m6olxubk19.execute-api.ap-south-1.amazonaws.com/health`
  - `StateMachineArn = arn:aws:states:ap-south-1:****3818:stateMachine:SeatingStateMachine-JuGQzEo8Ldy6`
  - `TableName = shaadi-seating-solver-SeatingTable-TKTXNDJBYEDK`
  - `DashboardName = shaadi-seating-solver-dashboard`
  - `WarmerScheduleName = shaadi-seating-solver-api-warmer`
  - `StateMachineLogGroupName = /aws/vendedlogs/states/shaadi-seating-solver-seating-workflow`
- **Lambda Configs (`python3.12`, all `ReservedConc=None`):**
  - `ApiFunction`: `512 MB / 29s`
  - `ValidateFunction`: `512 MB / 20s`
  - `SolveWorkerFunction`: `1769 MB / 25s`
  - `PickBestFunction`: `512 MB / 20s`
  - `SavePlanFunction`: `512 MB / 25s`
  - `ExplainConflictFunction`: `512 MB / 20s`
- **API Gateway HTTP API (`m6olxubk19`, `$default`):** `ThrottlingRateLimit = 10`, `ThrottlingBurstLimit = 20`
- **Step Functions Express:** `MapMaxConcurrency = 5`
- **Solver config:** `solver/config.py:18` `DEFAULT_SEEDS = (101, 202, 303, 404, 505)`, `solver/config.py:115` `solve_budget_sec = 9.0`, `backend/lambdas/common.py:31` `MAX_SOLVE_BUDGET_SEC = 9.0`

---

## STEP 2: LIVE MEASUREMENTS (`10:22:11–10:24:43 +05:30`)

### 2a. Timed `POST /solve` Runs (`Origin: https://main.d2q3i7xzaymsbe.amplifyapp.com`, `event_id: demo-baseline`)

| Run | Time (IST) | Seeds | HTTP | Client Total (ms) | SFN `timings.total_ms` | `validate_ms` | `solve_ms_per_seed` (`max`) | `pick_best_ms` | `save_ms` | `hv` (all 3) | Execution ARN (tail) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| Prior `09:50` audit | `09:50:28`→`09:50:55` | `1` (`101`) | `200` | `27,408.7` *(see 2d)* | `5,430` *(SFN logs)* | `1,554.41` *(CW cold)* | `620.00` *(CW cold)* | `2.56` *(CW cold)* | `2,019.00` *(CW cold)* | `0/0/0` | *(prior audit)* |
| **Run 1** | `10:22:12` | `1` (`101`) | `200` | **`6,345.3`** | `5,802.76` | `1,492.08` | `481.90` (`481.90`) | `0.25` | `1,557.47` | `0/0/0` | `ca154a0cd63b:3900a876...` |
| **Run 2** | `10:22:38` | `1` (`101`) | `200` | **`2,389.7`** | `1,883.58` | `255.55` | `482.29` (`482.29`) | `0.21` | `343.92` | `0/0/0` | `bd690ad74840:804430e8...` |
| **Run 3** | `10:23:00` | `1` (`101`) | `200` | **`2,630.2`** | `2,100.79` | `396.02` | `484.89` (`484.89`) | `0.20` | `346.18` | `0/0/0` | `abae6d39869a:d7aeebf6...` |
| **Run 4** | `10:23:23` | `1` (`101`) | `200` | **`3,589.9`** | `2,077.58` | `278.90` | `481.64` (`481.64`) | `0.20` | `342.58` | `0/0/0` | `65fd5a2789af:cdf28d6d...` |
| **Run 5** | `10:23:47` | `1` (`101`) | `200` | **`2,489.0`** | `1,984.30` | `254.52` | `484.33` (`484.33`) | `0.20` | `320.64` | `0/0/0` | `4ac989699207:d699797f...` |
| **Run 6 (UI payload)** | `10:24:11` | **`5`** (`101..505`) | `200` | **`2,912.9`** | `2,358.21` | `257.28` | `478.57–484.99` (`484.99`) | `0.84` | `341.24` | `0/0/0` | `59b578e4f44e:464d9ce4...` |

*(Runs 1–5 spaced 20s apart as specified; Run 6 added to verify full 5-seed parallel UI fan-out, which matches what the browser actually sends.)*

### 2b. CloudWatch Lambda `REPORT` Summary (`09:49–10:25 IST`)

| Lambda Function | Total Invocations | Cold | Warm | Cold Duration (ms) | Cold Init (ms) | Warm Duration (ms) | Max Mem Used |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ApiFunction` (`512 MB`) | `20` | `1` *(warmer overlap at `10:23:47`)* | `19` | `1.85` | `161.22` | `1.40–315.81` (`/health`/`seed`), `2,092.94–6,051.65` (`/solve`) | `45–100 MB` |
| `ValidateFunction` (`512 MB`) | `6` | `2` | `4` | `1,528.06–1,554.41` | `127.30–159.12` | `277.10–417.03` | `95–96 MB` |
| `SolveWorkerFunction` (`1769 MB`) | `9` | `5` *(incl. 3 in Run 6)* | `4` | `485.39–620.00` | `161.08–195.77` | `485.12–487.82` | `48 MB` |
| `PickBestFunction` (`512 MB`) | `6` | `2` | `4` | `2.56–3.02` | `126.23–156.15` | `2.52–3.03` | `45 MB` |
| `SavePlanFunction` (`512 MB`) | `7` | `2` | `5` | `1,999.60–2,019.00` | `168.31–169.18` | `669.44–802.11` | `95–97 MB` |
| `ExplainConflictFunction` (`512 MB`) | `0` | `0` | `0` | — | — | — | — |

### 2c. Step Functions Per-State Timing (from CloudWatch Vended Logs)

**Run 1 (cold downstream, 1 seed, `10:22:12`):** `ExecutionStarted` → `ExecutionSucceeded` = **`5,323 ms`**
- `CheckMode`: `0 ms` (`+0 → +0`)
- `ValidateSolve`: **`1,831 ms`** (`+0 → +1,831`; Lambda scheduled→started `28 ms`, started→succeeded `1,802 ms`)
- `SolveMap` (`1` seed): **`836 ms`** (`+1,831 → +2,667`; worker `834 ms` incl. `190.20 ms` cold init)
- `PickBest`: **`312 ms`** (`+2,667 → +2,979`; includes `156.15 ms` cold init + `3.02 ms` work)
- `IsFeasible`: `0 ms`
- `SavePlan`: **`2,344 ms`** (`+2,979 → +5,323`; includes `168.31 ms` cold init + `1,999.60 ms` boto3/DynamoDB write)

**Run 6 (warm Api/Validate/PickBest/Save, 5 parallel seeds with 3 cold `SolveWorker`s, `10:24:11`):** `ExecutionStarted` → `ExecutionSucceeded` = **`1,974 ms`**
- `ValidateSolve`: **`345 ms`** (`+0 → +345`)
- `SolveMap` (`5` parallel seeds, 3 cold): **`873 ms`** (`+345 → +1,218`; individual workers finished `+858`..`+1,217 ms`)
- `PickBest`: **`31 ms`** (`+1,218 → +1,249`)
- `SavePlan`: **`725 ms`** (`+1,249 → +1,974`)

### 2d. Root Cause of the Earlier `27.4 s` Outlier (`09:50 IST`)

Forensic CloudWatch evidence proves **the `27.4 s` measurement was NOT Lambda, Step Functions, Solver, DynamoDB, or concurrency queueing:**
- Prior `POST /events/seed-demo` ended at **`09:50:28.523`** (`Duration: 2,569.33 ms`).
- `ApiFunction` for `POST /solve` (`b0cc493f-6e36-43c9-9ee1-08c3d86d1dee`) did **NOT START** until **`09:50:49.868`**.
- Step Functions ran from `09:50:50.285` to `09:50:55.715` (**`5,430 ms`**).
- `ApiFunction` finished at **`09:50:55.920`** (**`Duration: 6,051.65 ms`** — actual AWS time was **`6.05 s`**).
- **`~21.35 seconds` (`09:50:28.52 → 09:50:49.87`) elapsed before `ApiFunction` was ever invoked** (transient client-to-API-Gateway network/DNS/TCP stall in the earlier Python `urllib` call).

**What actually dominates a true cold solve (`6.35 s`):**
1. **Cold `SavePlan` (`boto3`/DynamoDB client init + writes):** `1.56–2.02 s` cold vs `0.32–0.35 s` warm (`SavePlan` inside SFN `2.34 s` vs `0.73 s`).
2. **Cold `Validate` (`boto3`/DynamoDB client init + reads):** `1.49–1.55 s` cold vs `0.26–0.40 s` warm (`ValidateSolve` inside SFN `1.83 s` vs `0.35 s`).
3. **`SolveWorker` compute + cold Python init:** `0.48–0.62 s` + `0.16–0.20 s` init (only **`~0.87 s` total** for 5 parallel seeds even with 3 cold inits!).
4. **`PickBest`:** `~0.03 s` warm / `~0.31 s` cold.
5. **SFN + API GW overhead:** `~0.5 s`. **Zero concurrency queueing.**

---

## STEP 3: DECISION

- Worst observed cold total: **`6.35 s`** (**`<= 20 s`** ✅; even `09:50` server-side was `6.05 s` ✅)
- Warm totals: **`2.39–3.59 s`** (**`<= 12 s`** ✅)
- Full 5-seed parallel UI call (3 cold workers): **`2.91 s`** (**`<= 12 s`** ✅)
- **Action taken:** **NONE.** Per Step 3, zero code/infra/config changes, zero redeploys, `/health` version string left untouched (`"v4-win"`).

*(Observation noted for awareness only: account Lambda quota is `10` unreserved slots, so 1 judge calling 5 parallel seeds uses 6–7 slots; simultaneous clicks by 2 judges could momentarily contend for slots, though judging primarily reviews the `< 3:00` video.)*

---

## STEP 4–5: SKIPPED

Skipped per Step 3 rule (no code or config changed; `v5-live-deployed` remains live and untouched).

---

## STEP 6: DOCS & GIT

- Updated `LIVE_REPORT.md` to clear stale lines (repo Public HTTP `200`, `video/final_submission.mp4` + `video/sfn_workflow_20s.mp4`, latest `scripts/test_all.sh` benchmark numbers from `2026-12-20 09:53 IST`, and these Step 2 live perf measurements).
- `WRITEUP.md` untouched (all claims remain consistent with reproduced measurements).
- `STATUS.md` left untracked (not staged into git).
