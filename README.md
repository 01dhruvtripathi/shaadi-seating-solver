# Shaadi Seating Solver

Seat 400 winter-wedding guests safely — grandparents warm, wheelchairs accessible, feuding uncles apart, late RSVPs handled in seconds — built on AWS Amplify, Step Functions, Lambda & DynamoDB.

> **Live Demo:** https://main.d2q3i7xzaymsbe.amplifyapp.com (Judge Fast-Path: https://main.d2q3i7xzaymsbe.amplifyapp.com#judge)  
> **Demo Video (`≤ 3:00`):** `<DEMO_VIDEO_URL_AFTER_RECORDING>` *(upload-ready [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) **`2:53.90`** + [`video/v2/final_submission_v2.srt`](video/v2/final_submission_v2.srt) — cue-locked `en-IN-PrabhatNeural` narration, `30/30` cues `+0.05..+0.15s`, `0` unredacted IDs; v1 fallback preserved at `video/final_submission.mp4`)*  
> **Release:** **`v6-final`** *(live deployed, bug-hunted & verified in `ap-south-1`; see [`LIVE_REPORT.md`](LIVE_REPORT.md), [`PERF_LOG.md`](PERF_LOG.md) & [`BUGHUNT_REPORT.md`](BUGHUNT_REPORT.md); rollback tags: **`v5-live-perf`**, **`v5-live-deployed`**, **`v5-live`**, **`v4-audited`**, **`v4-win`**, **`v3-ux`**, **`v2-hardened`**, **`v1-baseline`**)* · **Region:** `ap-south-1` (Mumbai) · **License:** [MIT](LICENSE)  
> **GitHub Repository:** https://github.com/01dhruvtripathi/shaadi-seating-solver *(**Public**, `master` + tags incl. `v6-final` pushed, all 16 topics from [`github-topics.txt`](github-topics.txt))*  
> *No fabricated URLs or ARNs — account IDs are redacted (`<ACCOUNT_ID>`). If the API is unreachable, the app offers an honest, lazy-loaded `Offline sample, not live` fallback.*

---

## Verify in 60 Seconds

Start at [`JUDGES.md`](JUDGES.md) for the full criteria proof matrix, or open **`#judge`** (click **`For judges`** in the app header — https://main.d2q3i7xzaymsbe.amplifyapp.com#judge live, or `http://127.0.0.1:4173/#judge` locally) and click **`Run all 6 proofs`**:

1. **`Try the demo wedding`** — Solves `400` guests (`42` tables / `420` seats incl. Reserve `T41–T42`, `2` patio heaters, `2` cold doors, `3` windows) across 3 flavors (**`Comfort-first`**, **`Family-together`**, **`Fewest-changes`**) with **`0` rules broken** (`14/14` elders warm in `Comfort-first`, `6/6` wheelchairs at accessible aisle tables, `5/5` feud pairs separated).
2. **`Compare with simple seating`** — Live side-by-side comparison vs sequential list-order seating (**`16` broken hard rules**, `7` draughty elders, `6` wheelchair errors, `3` feud clashes, `27` split families vs solver's **`0`** broken rules and **`14/14`** warm elders).
3. **`Heater Off`** — Diagnoses exact infeasibility (**`14` elders need non-draughty seats, `0` available, deficit `14`**) and ranks **`4` concrete fixes** (`Apply Fix` re-solves to `0` broken).
4. **`Late RSVP`** — Freezes printed cards, adds the 5-guest Kulkarni family (`Pooja Kulkarni`, age 74 elder + 2 minors) → **`+5` added, `4` moved, `0` frozen moved**, cohesive at warm table **`T28`**.
5. **`How this runs on AWS`** — Opens the live pipeline diagram (`Amplify → HTTP API Gateway → Lambda → Step Functions Express → DynamoDB`), measured per-stage timing bars, Step Functions execution ARN/console link text, and per-solve cost formula explicitly labeled **`estimate`**.

---

## Architecture (`ap-south-1`)

![Shaadi Seating Solver AWS Architecture](assets/architecture.svg)

Live Express execution evidence (`5/5` succeeded, account ID redacted): [`docs/step-functions-run.txt`](docs/step-functions-run.txt) *(local redacted log, gitignored)*. Trace replay included as [`video/sfn_workflow_20s.mp4`](video/sfn_workflow_20s.mp4) (`20.00s`, built from CloudWatch Logs; optional manual AWS Console capture guide in [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md)).

### Where Each AWS Service Fits

Defined as code in [`backend/template.yaml`](backend/template.yaml) and [`backend/statemachine/seating_workflow.asl.json`](backend/statemachine/seating_workflow.asl.json).

| AWS Service | Role | Key Configuration |
| --- | --- | --- |
| **AWS Amplify Hosting** | Builds & hosts React 18 / Vite 7 SPA | [`frontend/amplify.yml`](frontend/amplify.yml), `appRoot: frontend`, `baseDirectory: dist`, env `VITE_API_URL` |
| **Amazon API Gateway (HTTP API v2)** | Throttled public API + strict CORS | **`10 req/s` rate / `20` burst**; `AllowedOrigins` (`CommaDelimitedList`, never `*`, `MaxAge: 600`); **6 routes**: `GET /health`, `POST /events`, `POST /events/seed-demo`, `POST /solve`, `POST /repair`, `GET /plan/{eventId}` |
| **AWS Lambda (Python 3.12, `x86_64`)** | Pure-stdlib handlers (`0`-byte `requirements.txt`, no layers) | `ApiFunction` (512 MB/29s), `ValidateFunction` (512 MB/20s), `SolveWorkerFunction` (1769 MB/25s, `SolveReservedConcurrency` default `5` / `MinValue: 0`, live deployed at `0` for new-account Lambda quota `10`, `9.0s` budget), `PickBestFunction` (512 MB/20s), `SavePlanFunction` (512 MB/25s), `ExplainConflictFunction` (512 MB/20s) |
| **AWS Step Functions (Express)** | Synchronous solve/repair fan-out | `StartSyncExecution`, `SolveMap` (`INLINE`, `MaxConcurrency: 5`), stage timings (`validate_ms`, `solve_ms`, `pick_best_ms`, `save_ms`, `explain_ms`), `Retry` & `Catch → FormatError` |
| **Amazon DynamoDB** | Single-table store (`PK`/`SK`) | `PAY_PER_REQUEST`, SSE enabled; `event#meta`, `table#<id>`, `guest#<id>`, `plan#<v>#meta` (conditional `attribute_not_exists`), `plan#<v>#<flavor>` |
| **Amazon EventBridge Scheduler** | Optional cold-start warmer | `ApiWarmerSchedule` (`shaadi-seating-solver-api-warmer`), `rate(5 minutes)` ping to `GET /health`, gated by **`EnableWarmer`** (`"true"|"false"`, default `"true"`), least-privilege IAM (`ApiFunction` ARN only) |
| **Amazon CloudWatch** | Dashboard, alarms & structured logs | Dashboard `shaadi-seating-solver-dashboard` (`DashboardName`), 3 alarms (`shaadi-seating-solver-api-5xx` `5xx > 3`, `shaadi-seating-solver-solve-errors` `Errors >= 2`, `shaadi-seating-solver-sfn-failed` `ExecutionsFailed >= 1` in 5m), log group `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow` (7-day retention, `IncludeExecutionData: false`) |
| **AWS SAM (IaC)** | Reproducible deploy & teardown | `backend/template.yaml`, `scripts/stage_backend.py`, `scripts/deploy.sh`, CloudFormation outputs incl. `ApiUrl`, `HealthUrl`, `DashboardName`, `WarmerScheduleName`, `StateMachineArn`, `TableName`, `StateMachineLogGroupName` |

---

## Run Locally in 3 Commands

Prerequisites: **Python 3.12** (3.10+ supported; pure stdlib, zero pip installs needed to run the server) and **Node.js 18+ / npm**.  
`data/demo_baseline.json` and `data/demo_heater_off.json` are already committed — **`scripts/gen_data.py` is not required** on a fresh clone.

### Windows (PowerShell)

```powershell
# 1. Terminal 1 — Start local pure-stdlib API server (defaults to http://127.0.0.1:8787)
py -3.12 -m backend.lambdas.local_api --port 8787

# 2. Terminal 2 — Install frontend dependencies
cd frontend; npm install

# 3. Terminal 2 — Start Vite dev server (connects to http://127.0.0.1:8787 by default)
npm run dev
```

### Bash (macOS / Linux / Git Bash)

```bash
# 1. Terminal 1 — Start local pure-stdlib API server (defaults to http://127.0.0.1:8787)
python3.12 -m backend.lambdas.local_api --port 8787

# 2. Terminal 2 — Install frontend dependencies
cd frontend && npm install

# 3. Terminal 2 — Start Vite dev server (connects to http://127.0.0.1:8787 by default)
npm run dev
```

---

## Test & Verification Commands

```bash
# Full local verification gate (Python tests + coverage, benchmark, stage, SAM/cfn-lint,
# bandit, online pip-audit, tsc, Vitest, Vite build, bundle budget, Playwright E2E + axe-core)
bash scripts/test_all.sh --with-audit --with-e2e

# Standard gate without online audit or browser E2E
bash scripts/test_all.sh

# Live AWS smoke verification (<= 30 HTTP requests; deployed stack outputs, account ID redacted)
make test-live API_URL="https://m6olxubk19.execute-api.ap-south-1.amazonaws.com" ORIGIN="https://main.d2q3i7xzaymsbe.amplifyapp.com" SFN_ARN="arn:aws:states:ap-south-1:<ACCOUNT_ID>:stateMachine:SeatingStateMachine-JuGQzEo8Ldy6"
```

Useful shortcuts from [`Makefile`](Makefile): `make test-all`, `make bench`, `make stage`, `make sam-validate`, `make deploy`.

---

## Verified Numbers

`solver/*.py` and `tests/golden/baseline_golden.json` have **0 diff** vs `v2-hardened` and `v3-ux`. Full details: [`BENCHMARK.md`](BENCHMARK.md), [`FINAL_REPORT.md`](FINAL_REPORT.md), and [`WIN_LOG.md`](WIN_LOG.md).

| Check | Measured Result | Source |
| --- | --- | --- |
| Solver benchmark (Python 3.12.10, 20 seeds) | `comfort`: **`10.24 → 4.58 ms/1k`** (**`-55.3%`, `2.24×`**), **`0.666s → 0.149s`**, `20/20` feasible (`301.71`); `family` `4.23 ms/1k` (`0.137s`, `656.48`); `fewest_changes` `3.20 ms/1k` (`0.104s`, `706.72`) | [`BENCHMARK.md`](BENCHMARK.md) (`v4-win`) |
| Naive list-order baseline vs solver | Naive: **`16` hard violations** (`elder_draughty: 7`, `feud: 3`, `wheelchair_inaccessible: 6`), `2/14` warm, `27/110` families split vs Solver: **`0` hard violations**, `14/14` warm (`comfort`), `0` split (`family`) | [`BENCHMARK.md`](BENCHMARK.md) (`v4-win`) |
| Scale matrix & T3/T4 | **`12/12`** scale (`100–500` × `8/10/12`, max **`0.508s ≤ 9.0s`**); T3 Late RSVP **`15/15`** `hv=0, mv=4, frz=0, late=['T28']` (`7–8 ms`); T4 auto-apply **`3/3`** `hv=0` | [`BENCHMARK.md`](BENCHMARK.md) (`v4-win`) |
| Backend contract & IaC (`v6-final`) | `stage_backend.py`: `20` files (`765.4 KiB`, `783,795 B`); `sam validate --lint` **exit 0**; `cfn-lint` **exit 0**; backend contract pytest **`33/33` passed** (`v4-win`) | [`WIN_LOG.md`](WIN_LOG.md) · [`BUGHUNT_REPORT.md`](BUGHUNT_REPORT.md) |
| Frontend build & bundle (`v6-final`) | `tsc --noEmit && vite build` PASS; local entry `index-BvYlKeMW.js` **`346.12 kB` raw / `102.94 kB` gzip** (`≤ 450 kB / 110 kB`, Vite decimal `354.42 kB`); lazy `offline_sample` **`138.73 kB` raw / `18.72 kB` gzip** (`143,554 B` JSON); 19 chunks total `619.81 kB` raw (`172.12 kB` gzip) | [`LIVE_REPORT.md`](LIVE_REPORT.md) · [`BUGHUNT_REPORT.md`](BUGHUNT_REPORT.md) |
| Full `v6-final` regression gate | **`91/91` pytest** (`91%` coverage, `139.57s`), **`44/44` Vitest** (6 files, incl. **`1,000/1,000`** Python↔TS rule parity & **`269/269`** EN/HI keys), **`11/11` Playwright E2E** (3 specs), **`22/22` local + `23/23` live axe-core** (`0/0/0` crit/ser/mod), `bandit`/`pip-audit`/`npm audit` clean | [`BUGHUNT_REPORT.md`](BUGHUNT_REPORT.md) · [`AUDIT_REPORT.md`](AUDIT_REPORT.md) |
| Live AWS deploy & smoke (`v6-final`) | Stack **`UPDATE_COMPLETE`** (**30** resources, `/health` `version: "v5-final"`, `X-Request-Id` CORS); Amplify Job **`3`** `SUCCEED` (`21/21` SHA256 match, 5 security headers live); `test_live.py` **`13/13`**; live perf cold **`6.35s`**, warm **`2.39–3.59s`**, 5-seed **`2.91s`**; oracle **`15/15`** `0` mismatches; EventBridge warmer **`12/hr` baseline** (`0` errors); alarms **`3/3 OK`** | [`LIVE_REPORT.md`](LIVE_REPORT.md) · [`PERF_LOG.md`](PERF_LOG.md) · [`BUGHUNT_REPORT.md`](BUGHUNT_REPORT.md) |
| Live Lighthouse, E2E, axe & video (`v6-video`) | Lighthouse `13.9.1`: **Desktop `100/100/100/100`**, **Mobile `83/100/100/100`**; **`13/13`** post-fix live UI checks (`0` errors, mobile `375/375`); WebKit `PASS`; [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) **`2:53.90`** (`16.60 MiB`, `30 fps`, `30/30` cues locked) | [`BUGHUNT_REPORT.md`](BUGHUNT_REPORT.md) · [`VIDEO_REPORT.md`](VIDEO_REPORT.md) |

---

## Judging Throttling & Worst-Case Cost (`ap-south-1`, Estimate)

Stack guardrails in [`backend/template.yaml`](backend/template.yaml):
- **HTTP API throttling:** **`10 req/s` steady rate**, **`20` burst**
- **Compute cap:** `SolveWorkerFunction` (`1769 MB`, template `Default: 5`, `MinValue: 0`; deployed live at `SolveReservedConcurrency=0` due to new-account Lambda `ConcurrentExecutions: 10` quota, so all 5 parallel `SolveMap` seeds run in the 10 unreserved slots)
- **Cold-start warmer:** **`EnableWarmer=true`** (`rate(5 minutes)` EventBridge Scheduler ping to `GET /health`; verified live: `3` fires in `≥ 10 min`, `0` target errors, `ApiFunction` `2.42 ms` warm hit; `8,640` pings/month → `< $0.002/mo` Lambda requests, `$0.00` in free tier)

**Unit pricing (`ap-south-1` Mumbai, queried 2026-12-19 — estimate only):**
- **Lambda (`x86_64`):** `$0.20 / 1M` requests, `$0.0000166667 / GB-s` *(Free tier: 1M req + 400,000 GB-s/mo)*
- **Step Functions Express:** `$1.00 / 1M` executions, `$0.00001667 / GB-s` (`~$0.060 / GB-hr`; no free tier)
- **API Gateway HTTP API:** `$1.00 / 1M` request units *(free tier 1M/mo first 12 months)*
- **DynamoDB On-Demand:** `$0.71 / 1M` WRUs, `$0.1425 / 1M` RRUs, `$0.285 / GB-mo` *(25 GB always-free)*

**Worst-case saturated cost (estimate):** *SolveWorker compute only* (`5 × 1769/1024 × 3,600 s × $0.0000166667`) is **`~$0.52/hr`** (`$0.518/hr`) outside the free tier (`$0.00` within the 400,000 GB-s/mo free tier). Total sustained **`10 req/s` (`36k req/hr`) worst-case** including HTTP API, Step Functions Express, Lambda requests, `ApiFunction`, and DynamoDB is **`~$0.94–$1.09/hr` outside the free tier** (`$0.00` within free tier). Set an AWS Budgets alert (`$0.01` zero-spend or `$5/mo`) before deploying.

---

## Brief Alignment & Key Capabilities

| Winter Hacks Prompt Requirement | How Shaadi Seating Solver Delivers |
| --- | --- |
| **Seat 400 winter-wedding guests** | `400` guests (`110` families) in a 24m × 18m winter pavilion (`40` main tables + `2` labeled Reserve tables `T41–T42` = **`420` seats**, honestly covering `406` baseline / `411` post-repair seat-equivalents due to `+6` wheelchair extra seats and `+5` late RSVP). |
| **Grandparents away from the draught** | Physics-based warmth model (`w / (1 + d^2)`); `14/14` elders seated warm in `Comfort-first`; non-color flame/hatch/snowflake glyphs (WCAG 1.4.1). |
| **Wheelchair accessibility** | `6/6` wheelchair users at accessible central-aisle tables (`2` seat-equivalents each, max `2`/table). |
| **Feuding uncles apart** | `Ramesh Sharma (Chacha)` & `Suresh Verma (Mama)` + `4` extra feud pairs separated with dashed feud arcs and `Why here?` explanations. |
| **Late RSVP around printed cards** | 3-stage repair adds the 5-guest Kulkarni family → **`+5` added, `4` moved, `0` frozen moved** at warm **`T28`**, plus `Preview who moves`. |
| **Planner workflows** | Forgiving CSV import with fix hints, drag-and-drop & click-to-move with instant `0ms` browser rule checks (`1,000/1,000` parity), 20-step Undo/Redo, lock-honoring re-solve, **EN/हिंदी** toggle, optional ceremony table names (`T01 · Haldi`, etc.), shareable `?event=shaadi-<16-hex>` links, WhatsApp summary, formula-safe CSV export, `Table Place Cards (42 tables)` preview modal, and `#judge` 6-proof view. |

---

## Deploy (`ap-south-1`), Rollback & Teardown

Full step-by-step instructions: [HUMAN_TODO.md](HUMAN_TODO.md).

```bash
# 1. Deploy backend to ap-south-1 (defaults to EnableWarmer=true)
bash scripts/deploy.sh

# 2. Deploy frontend on AWS Amplify Hosting (appRoot: frontend, env VITE_API_URL=https://m6olxubk19.execute-api.ap-south-1.amazonaws.com)

# 3. Lock strict CORS allowlist to your live Amplify URL
AMPLIFY_ORIGIN="https://main.d2q3i7xzaymsbe.amplifyapp.com" bash scripts/deploy.sh

# 4. Run capped live smoke verification (<= 30 HTTP requests)
make test-live API_URL="https://m6olxubk19.execute-api.ap-south-1.amazonaws.com" ORIGIN="https://main.d2q3i7xzaymsbe.amplifyapp.com" SFN_ARN="arn:aws:states:ap-south-1:<ACCOUNT_ID>:stateMachine:SeatingStateMachine-JuGQzEo8Ldy6"

# Rollback tags (if ever needed)
git checkout v3-ux && bash scripts/deploy.sh
git checkout v2-hardened && bash scripts/deploy.sh
git checkout v1-baseline && bash scripts/deploy.sh

# Teardown (ONLY after judging officially ends)
sam delete --stack-name shaadi-seating-solver --region ap-south-1
```

*(Also delete the Amplify app in AWS Console and verify zero active resources in Billing Console.)*

---

## Honest Scope Notes & Known Limitations

- **Live AWS deployment verified (`ap-south-1`):** Stack `shaadi-seating-solver` (`30` resources, `UPDATE_COMPLETE`, `/health` `v5-final`) and Amplify Hosting (`d2q3i7xzaymsbe`, Job **`3`**, `21/21` SHA256 match) are live and verified via [`scripts/test_live.py`](scripts/test_live.py) (`13/13`), [`PERF_LOG.md`](PERF_LOG.md) (cold `6.35s`, warm `2.39–3.59s`, 5-seed `2.91s`), [`BUGHUNT_REPORT.md`](BUGHUNT_REPORT.md) (`15/15` oracle `0` mismatches, `23/23` + `8/8` live axe `0/0/0`), and EventBridge warmer (`12/hr` baseline, `0` errors). New-account Lambda quota is `10`, so `SolveReservedConcurrency=0` was used live (`Default: 5` remains in template for higher-quota accounts).
- **W9 (Amazon Bedrock natural-language rules) skipped honestly:** Not implemented / no Bedrock model access configured, so W9 was skipped rather than mocked.
- **Cost figures are estimates:** Calculated from verified `ap-south-1` unit pricing (`WIN_LOG.md`, queried 2026-12-19) with formulas shown transparently in the UI and above.
- **Unauthenticated `?event=<id>` share links:** Events use unguessable `shaadi-<16-hex>` IDs (`secrets.token_hex(8)`) — use demo or non-sensitive planning data.
- **Offline fallback is strictly labeled:** [`frontend/src/data/offline_sample.json`](frontend/src/data/offline_sample.json) (`143,554` bytes of real solver output) lazy-loads only when the API is unreachable and shows an amber **`Offline sample, not live`** banner.
- **Additional known limitations ([`BUGS.md`](BUGS.md)):** `GET /plan/{id}?version=N` pairs historical assignments with the current mutable `guests` list (`BUG-007`); `execution_arn` contains the AWS account ID for console deep links while `state_machine_arn_hint` redacts it (`BUG-010`, redacted inside `video/v2/final_submission_v2.mp4`); light-only ivory stationery palette (`BUG-011`); `LateRsvpModal` caps family size at `10` (`BUG-013`); minor `aria-allowed-role` axe hints on solved floor plans (`0` crit/ser/mod, `BUG-014`); Firefox cached binary timed out (`UNKNOWN`; Chromium & WebKit `PASS`). *(All 6 Lambda log groups + SFN log group now have `7`-day retention verified live — `BUG-009` closed.)*
- **Tooling notes:** `Gyan.FFmpeg 9.1` is installed; primary upload-ready demo is [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) (`173.90s` / `2:53.90`, `30 fps`, `en-IN-PrabhatNeural` via `edge-tts 7.4.2`, sidecar [`video/v2/final_submission_v2.srt`](video/v2/final_submission_v2.srt) `39` cues, plus own-voice kit in `video/v2/own_voice/`; v1 fallback preserved at `video/final_submission.mp4`). Live **Lighthouse `13.9.1`** (`npx lighthouse`) measured **Desktop `100/100/100/100`** and **Mobile `83/100/100/100`**.

---

## Documentation Index

| Document | Purpose |
| --- | --- |
| [`JUDGES.md`](JUDGES.md) | 60-second verification path + 5-criterion proof matrix |
| [`BENCHMARK.md`](BENCHMARK.md) | 20-seed `naive`/`random`/`greedy`/`SA_V1`/`SA_V2` benchmarks, 12-case scale matrix, T3/T4 proofs |
| [`IMPACT.md`](IMPACT.md) | 3 real-world personas and pain-to-solution mapping (zero invented stats) |
| [`WRITEUP.md`](WRITEUP.md) | Submission-ready writeup (`< 600` words main, `< 120` words bullets) |
| [`VOICEOVER.md`](VOICEOVER.md) | 9-segment **2:53.90 (`173.90s`)** v2 cue-locked narration script (`362` words, `133.1 wpm` active) |
| [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md) | Upload-ready `final_submission.mp4` disclosure + optional human voiceover / AWS Console clip guide |
| [`SHOTLIST.md`](SHOTLIST.md) | Manual 1920×1080 click-by-click recording guide |
| [`DEMO.md`](DEMO.md) | Demo recording workflow, live clip kit & live judging tips |
| [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md) | Every Winter Hacks form field, attachment, and remaining human step |
| [`HUMAN_TODO.md`](HUMAN_TODO.md) | Completed AWS checklist + remaining human submission & teardown steps |
| [`FINAL_REPORT.md`](FINAL_REPORT.md) · [`LIVE_REPORT.md`](LIVE_REPORT.md) · [`BUGHUNT_REPORT.md`](BUGHUNT_REPORT.md) · [`VIDEO_REPORT.md`](VIDEO_REPORT.md) | Full test matrix, live AWS deployment, bug-hunt & v2 video verification reports |
| [`LIVE_LOG.md`](LIVE_LOG.md) · [`PERF_LOG.md`](PERF_LOG.md) · [`BUGHUNT_LOG.md`](BUGHUNT_LOG.md) · [`VIDEO_LOG.md`](VIDEO_LOG.md) · [`VIDEO_AUDIT.md`](VIDEO_AUDIT.md) · [`BUGS.md`](BUGS.md) · [`ROLLBACK.md`](ROLLBACK.md) · [`UX_LOG.md`](UX_LOG.md) · [`HARDEN_LOG.md`](HARDEN_LOG.md) · [`WIN_LOG.md`](WIN_LOG.md) | Phase-by-phase engineering, perf, bug-hunt, video audit & pricing logs |
| [`LICENSE`](LICENSE) | MIT License |
