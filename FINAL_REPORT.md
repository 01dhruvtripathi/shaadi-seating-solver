# Shaadi Seating Solver — Final Report (v2 Hardened)

Generated: 2026-12-19 IST (branch `hardening`, rollback tag `v1-baseline` -> `6f8c0d4`; target submission buffer: **Sunday Dec 20, 2026, 10:00 PM IST**).

All numbers below are sourced verbatim from [`HARDEN_LOG.md`](HARDEN_LOG.md) and the unified test-gate run (`bash scripts/test_all.sh --with-audit --with-e2e`, **EXIT 0 in `4m12s`**).

---

## Full Test Matrix (#1–#15)

| # | Test Category | Command / Tool | Status | Measured Result & Coverage |
| ---: | --- | --- | --- | --- |
| 1 | Unit, 10k-move delta fuzz, config validation | `pytest tests/test_warmth.py tests/test_cost_incremental.py tests/test_matrix_solver.py` | **PASS** | 10,000 moves w/ 45 frozen: `max_cost_err=3.725e-09`, `max_delta_err=3.480e-09`, `max_hv_err=0`; `solver` **90%** (`config` 99%, `cost` 98%, `models` 97%, `warmth` 97%) |
| 2 | Property-based (`hypothesis`) | `pytest tests/test_matrix_solver.py` | **PASS** | **30/30** deterministic examples (`derandomize=True`, guests `4..30`): total assignment, `hv=0`, `frozen_moved=0`, seed determinism |
| 3 | Golden regression snapshot | `tests/golden/baseline_golden.json` (seeds `101..505` × 3 flavors) | **PASS** | Exact match on `hard_violations`, `total_cost`, `soft_cost`, `table_indices_sha256`; **+0.00 delta vs v1** (`301.71 / 656.48 / 706.72`) |
| 4 | Edge cases & T3 repair suite | `pytest tests/test_repair_acceptance.py tests/test_matrix_solver.py` | **PASS** | 0 elders, all elders, 0/max WC, huge family, K5 clique, 1 table, 0 free seats, `[]`, unicode/emoji, 120+ char names; demo `F_LATE_DEMO`: **15/15** `hv=0, mv=4, frz=0, late=['T28']` (`0.007–0.010s`) |
| 5 | Scale/perf & T4 top-fix auto-apply | `scripts/benchmark_solver.py` + `tests/test_matrix_solver.py` | **PASS** | **12/12** scale matrix (`100/250/400/500` × `8/10/12`), all `hv=0`, max wall `0.528s` unified (`0.655s` standalone, budget `9.0s`); T4 auto-apply **3/3** (`heater_off`, `wc_shortage`, `cap_shortage`) → `hv=0` |
| 6 | JSON Schema contract (`jsonschema` Draft 2020-12) | `pytest tests/test_matrix_backend.py` | **PASS** | Validated `guest`, `table`, `venue`, `plan`, `repair_io` schemas against API responses, DDB items, Lambda outputs + negative rejection cases |
| 7 | `moto` DynamoDB & validation hardening | `pytest tests/test_backend_handlers.py tests/test_matrix_backend.py` | **PASS** | **21/21** passed; `lambdas` **90%** (`explain_conflict` 94%, `api_handler` 93%, `save_plan` 93%, `common` 91%, `solve_worker` 91%, `local_api` 87%, `pick_best` 85%, `validate` 76%); idempotent `seed_hash`, conditional write bump & `409`, 256 KB / 1000-guest / rule-400 checks, `429` throttling, safe `500` |
| 8 | State machine ASL & IaC lint | ASL interpreter + `sam validate --lint` + `cfn-lint` | **PASS** | All 6 Tasks have `TimeoutSeconds`, `Retry`, `Catch` → sanitized `FormatError`; `SolveMap` `MaxConcurrency=5` + `request_id`; `sam validate --lint --region ap-south-1` **exit 0**; `cfn-lint` **exit 0** |
| 9 | Resilience & fault injection | `pytest tests/test_matrix_backend.py` | **PASS** | Exhausted transient `SolveWorker` retries (4 attempts), simulated timeout returns safely without hang, worker exception → HTTP `500 WORKFLOW_FAILED` with zero leaks & `request_id` intact |
| 10 | Live AWS smoke verification (`ap-south-1`) | `scripts/test_live.py` (`make test-live`) | **BLOCKED (scripted)** | No `~/.aws` / `AWS*` env vars locally; capped `<= 30`-request script ready (seed, 3× solve cold+warm, repair, `heater_off`, 400/oversized, strict CORS preflight, 429 note) — see [HUMAN_TODO.md](HUMAN_TODO.md) |
| 11 | Security & static analysis | `bandit`, `pip-audit`, `npm audit`, secret scans, IAM/CORS checks | **PASS** | `bandit -ll -q` **0 med/high**; `pip-audit -r requirements-dev.txt` **0 vulns**; `npm audit` **0 vulns**; `git log -p --all` & working-tree secret scans **0 hits**; zero `*` CORS, minimal scoped IAM |
| 12 | Frontend unit tests (Vitest + Testing Library) | `npm --prefix frontend test -- --run` | **PASS** | **15/15 passed** (`2/2` files, `3.36s` unified / `2.92s` standalone): `csv.test.ts` (4), `components.test.tsx` (11 covering all 5 components) |
| 13 | End-to-end Playwright (`1280×800` + `375×812`) | `CI=1 npx playwright test --retries=0` | **PASS** | **4/4 passed** (`53.9s` unified / `52.5s` standalone): solve, Why Here + Freeze, flavor tabs, search, Late RSVP (`+5`, `moved_count=4`, `frozen_moved=0`), CSV (`405` rows), Heater Off + Apply Fix, API-down Retry, mobile `375/375` zero overflow |
| 14 | Accessibility (`@axe-core/playwright`) & bundle budget | Axe on 5 screens + `node frontend/scripts/check_bundle.mjs` | **PASS** | **0 critical / 0 serious / 0 moderate** on all 5 screens (`minor`: 0–1); bundle `index-BVqzfLOS.js` **`267,224 B` (`260.96 kB` raw / `78.31 kB` gzip)** ≤ `350 kB / 110 kB` |
| 15 | Mutation testing (`mutmut` on `solver/cost.py`) | Optional cap item | **SKIPPED** | Deferred intentionally; `cost.py` has `98%` line coverage + 10k-move exact oracle fuzz |

**Unified Python Suite Total:** **`78/78` passed** (`94.78s`, `COVERAGE_CORE=sysmon`), **`90%` TOTAL coverage** (`4,993` statements, `487` missed — `solver` `90%`, `lambdas` `90%`). Backend staged bundle: `20` files (`731.3 KB`), `0`-byte `requirements.txt`.

*(Note: `backend/lambdas/local_api.py` bugs caught during Matrix #7/#9 — uninitialized `request_id` on malformed JSON and unguarded `Content-Length` — were fixed and re-verified before the unified gate run. Frontend axe-core bugs caught on the first run — `nested-interactive`, contiguous SVG `label-content-name-mismatch`, and `.btn:disabled` transition contrast — were fixed and re-verified at `0/0/0`.)*

---

## Solver Benchmark: Before (v1) vs After (v2)

Dataset: `data/demo_baseline.json` (`400` guests, `42` tables / `420` seats), Python `3.12.10`, `20` seeds.

| Run / Flavor | Mean Cost | Min – Max | Feasible | Mean Wall Time | ms / 1000 Moves | Imp vs Random / Greedy | Relaxed LB / Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `RANDOM(20)` (v1 ref) | 6,636,485.60 | 5,508,873.9 – 7,759,372.6 | 0/20 | — | — | — | — |
| `SA_V1(20)` — `comfort` (v1 ref) | 301.71 | 301.71 – 301.71 | 20/20 | `0.666s` | **`10.24`** (`9.02–15.16`) | — | — |
| `RANDOM(20)` (v2 bench) | 6,534,133.52 | — | 0/20 | — | — | — | — |
| `GREEDY(20)` — `comfort` | 632.37 | — | 20/20 | — | — | — | — |
| **`SA_V2(20)` — `comfort`** | **301.71** | 301.71 – 301.71 | **20/20** | **`0.157s`** (`0.168s`*) | **`4.82`** (`5.17`*) | **99.9954% / 52.29%** | `43.79` / `85.48%` |
| **`SA_V2(20)` — `family`** | **656.48** | 656.48 – 656.48 | **20/20** | **`0.138s`** | **`4.24`** (`4.40`*) | 99.9900% / 0.00% | `132.62` / `79.80%` |
| **`SA_V2(20)` — `fewest_changes`** | **706.72** | 706.72 – 706.72 | **20/20** | **`0.101s`** | **`3.11`** (`3.29`*) | 99.9892% / 0.00% | `56.96` / `91.94%` |

*\*Standalone `solver-opt-2` run vs. unified `scripts/test_all.sh` run (`comfort` **`-52.9%` / `2.12×` faster** standalone, **`-49.5%`** unified; mean wall **`4.24×` faster** standalone). Golden delta vs v1: **`+0.00`** across all 5 seeds × 3 flavors.*

- **Scale Matrix (`100/250/400/500` × table sizes `8/10/12`):** `12/12` PASS, all `hv = 0`, max wall **`0.528s`** unified (`0.655s` standalone, well inside `9.0s` budget).
- **T3 Repair (`demo_baseline` + `F_LATE_DEMO` 5 guests, 40 frozen, 5 seeds × 3 flavors):** `15/15` runs **`hv = 0, mv = 4, frz = 0, late = ['T28']` (warm)** in **`0.007–0.010s`**.

---

## Live Endpoints & ARNs

- **Live API URL (`ApiUrl`):** *Not yet deployed — pending human AWS credentials (`ap-south-1`).*
- **Step Functions State Machine ARN (`StateMachineArn`):** *Not yet deployed — see [HUMAN_TODO.md](HUMAN_TODO.md) Step 3.*
- **Amplify URL:** *Not yet deployed — see [HUMAN_TODO.md](HUMAN_TODO.md) Step 4.*
- **Scripted live verification command (once deployed):**
  ```bash
  python scripts/test_live.py \
    --api-url "<ApiUrl>" \
    --origin "<AmplifyUrl>" \
    --sfn-arn "<StateMachineArn>" \
    --region ap-south-1
  ```
- **Local verified endpoints:** `http://127.0.0.1:4173/` (`vite preview`) + `http://127.0.0.1:8787` (`py -3.12 -m backend.lambdas.local_api --port 8787`).

---

## Cuts, Deferred Items & Known Limitations

- **Live Test #10 blocked on creds:** `~/.aws` and `AWS*` env vars are absent locally; fully scripted in [`scripts/test_live.py`](scripts/test_live.py) (`<= 30` requests).
- **Optional Test #15 (`mutmut`) skipped:** Covered by `cost.py` `98%` line coverage + 10k-move exact oracle fuzz.
- **Lighthouse CLI not installed:** Verified instead via `@axe-core/playwright` (`0/0/0` crit/ser/mod across 5 screens) + bundle budget (`260.96 kB` raw / `78.31 kB` gzip).
- **`/repair` HTTP envelope wrapper:** Adds `mode`, `execution_arn`, `request_id` around the frozen `schemas/repair_io.schema.json` `RepairResponse` canonical subset so v1 schemas remain untouched.
- **420-seat demo venue:** 40 main tables + 2 clearly labeled Reserve tables (`T41`, `T42`) satisfy `406` baseline / `411` post-repair seat-equivalents honestly.
- **Strict CORS requires `AMPLIFY_ORIGIN`:** `AllowedOrigins` no longer defaults to `*`; pass `AMPLIFY_ORIGIN=<AmplifyUrl>` on redeploy after Amplify setup.
- **Local threading vs Lambda fan-out:** `local_api.py` shares the Python GIL across 5 threads; on AWS Lambda each seed runs in its own isolated `1769 MB` container.

---

## HUMAN_TODO Checklist (Summary)

Full commands in [HUMAN_TODO.md](HUMAN_TODO.md):

1. Configure AWS CLI (`ap-south-1`, SSO or least-privilege IAM — `SAM CLI 1.175.0` already installed).
2. Set AWS Budgets billing alert (`$0.01` zero-spend or `$5`/`$10` monthly).
3. Run `bash scripts/deploy.sh` and record `ApiUrl`, `StateMachineArn`, `TableName`, `StateMachineLogGroupName`.
4. Deploy frontend via AWS Amplify Hosting (`appRoot: frontend`, `VITE_API_URL=<ApiUrl>`), then re-run `AMPLIFY_ORIGIN=<AmplifyUrl> bash scripts/deploy.sh`.
5. Run `make test-live` / `scripts/test_live.py` (`<= 30` requests) and inspect CloudWatch Logs.
6. Verify student status on **AWS Builder Center** and confirm GitHub repo is public & secret-free.
7. Record the **3-minute demo video** following [DEMO.md](DEMO.md).
8. Submit Winter Hacks form **before Sunday Dec 20, 2026, 10:00 PM IST**.

---

## Rollback & Teardown

```bash
# Rollback to v1 baseline
git checkout v1-baseline && bash scripts/deploy.sh

# Teardown after judging ends
sam delete --stack-name shaadi-seating-solver --region ap-south-1
```

*(Also delete the Amplify app from the AWS Amplify Console after judging ends.)*
