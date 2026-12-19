# Shaadi Seating Solver — Phase 2 Hardening Log

Started: 2026-12-19 21:24:15 +05:30 (Hard freeze: Sunday Dec 20, 02:24:15 IST / 5-hour cap, well before 14:00 IST).

## Git Safety
- Default branch: `master` (HEAD commit `6f8c0d4`).
- Tagged baseline: `v1-baseline` -> `6f8c0d4`.
- Working branch: `hardening` (will merge into `master` and tag `v2-hardened` only after test matrix is green).
- Rollback plan: `git checkout v1-baseline` and redeploy.

## Environment & AWS Check (21:24 IST)
- `~/.aws` directory: absent; no `AWS*` env vars present -> live Test #10 (AWS redeploy/curl/429/CORS) will be kept scripted (`scripts/test_live.py` / `make test-live`) and clearly documented in `HUMAN_TODO.md` unless credentials appear before freeze.
- Installed CLIs: `python 3.10.11`, `py -3.12 (3.12.10)`, `node v24.18.1`, `npm 11.16.0`, `git 2.54.0`, `sam 1.175.0`, `docker 29.6.1`.

## Assumptions
1. Branch naming: repo uses `master` instead of `main`; tagged `v1-baseline` on `master` and created `hardening` off it.
2. Frozen contract (`solver/models.py`, `schemas/*.schema.json`): remains frozen unless a logged, deliberate edit is required; all new API/validation fields remain backward compatible with v1 schemas.
3. Lambda runtime stays **100% pure Python 3.12 stdlib** (`requirements.txt` remains 0 bytes in `backend/dist_src/`). All test/security/lint packages (`pytest`, `pytest-cov`, `hypothesis`, `moto`, `jsonschema`, `bandit`, `pip-audit`, `cfn-lint`) live exclusively in `requirements-dev.txt` / `.venv-dev/`.
4. Repair ripple realism (T3): in `repair` mode, solver tries zero-move insertion first (honoring arriving family cohesion + elder warmth + hard rules), then minimal ejection chains (1-hop / 2-hop non-frozen shifts), then bounded local search. Because `demo_baseline.json` has 406/420 seats used with scattered single gaps and packed warm tables, inserting `F_LATE_DEMO` (5 guests incl. elder `Pooja Kulkarni, 74` + 2 minors) coherently triggers an authentic 3–8 guest ripple (<=12) with per-guest ripple explanations. Existing `test_repair_acceptance.py` stays untouched and passing!
5. T1 validation caps: max `1000` guests per event/request, max API HTTP request body `256 KB`, duplicate guest/table/fixture IDs rejected with HTTP `400`, unknown table IDs / self-feuds / families with minors and no guardian rejected with HTTP `400`, never `500` or tracebacks to clients.
6. CORS hardening (Test #11): `backend/template.yaml` `AllowedOrigin` parameter changes from `"*"` to explicit comma-separated origin list parameter (`AllowedOrigins` defaulting to `http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173` — Amplify URL added via deploy parameter!). `api_handler.py` validates incoming `Origin` header against the allowlist instead of echoing `*` blindly!
7. Frontend test matrix (#12–#14): uses `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `jsdom`, `@playwright/test`, `@axe-core/playwright`, and bundle size budget check (`dist/assets/*.js <= 350 kB` raw / `<= 110 kB` gzip).

## Phase Timestamps & Log
- **Start / Git Safety**: `2026-12-19 21:24:15 +05:30` — tagged `v1-baseline` (`6f8c0d4`), branched `hardening`.
- **v1-Baseline Solver Snapshot (Py 3.12, `data/demo_baseline.json`, 20 seeds, `comfort`)**:
  - `V1_RANDOM(20)`: `mean=6,636,485.6`, `min=5,508,873.9`, `max=7,759,372.6`, `feasible=0/20`
  - `V1_SA(20)`: `mean=301.71`, `min=301.71`, `max=301.71`, `feasible=20/20`, `mean_t=0.666s`
  - `V1_SA ms/1000 moves`: `mean=10.24` (`min=9.02`, `max=15.16`)
- **Hardening Tracks T1–T6**: dispatched in parallel (`solver-opt`, `lambdas`, `sam-infra`, `ui-shell`, `floorplan`, `panels`).
- **Resume (`2026-12-19 21:32:32 +05:30`)**: hard freeze `2026-12-20 02:32:32 +05:30` (5h cap, well before 14:00 IST). `~/.aws` still absent, no `AWS*` env vars -> Test #10 stays scripted (`scripts/test_live.py`) + `HUMAN_TODO.md`. Partial `solver/cost.py` compiles cleanly (`py_compile` exit 0); `frontend/scripts/check_bundle.mjs`, `setup.ts`, `csv.test.ts` present. Dispatched `solver-opt-2`, `backend-tests`, `solver-matrix`, `fe-qa-2`.
- **Backend/Contract/State-Machine/Resilience/Security (`21:41 IST`, `backend-tests` #59)**: **21/21 passed**, **90% `lambdas` coverage**, `cfn-lint` exit 0, `sam validate --lint` exit 0, `bandit` exit 0 (0 med/high), `pip-audit` exit 0 (0 vulns), `git log -p` secret scan 0 hits. Caught 2 small `local_api.py` bugs (`request_id` init + `Content-Length` guard) -> dispatched to `lambdas` (#60).
- **T2/T3/T4 Solver Hardening (`21:41 IST`, `solver-opt-2` #61)**:
  - Speed (`comfort`, Py 3.12, 20 seeds): **`10.24 -> 4.82 ms/1000 moves` (`-52.9%`, 2.12x faster)**; mean wall **`0.666s -> 0.157s` (4.24x faster)**; `family` `4.24 ms/1k` (`0.138s`), `fewest_changes` `3.11 ms/1k` (`0.101s`).
  - Feasibility: **20/20 seeds** `hv=0` across all 3 flavors; `comfort` `301.71` vs random `6,534,133.52` (`99.9954%` imp) & greedy `632.37` (`52.29%` imp), relaxed LB `43.79`.
  - Scale matrix (`100/250/400/500` × `8/10/12`): **12/12 PASS**, all `hv=0`, max wall `0.655s` (`<= 9.0s` budget).
  - T3 Repair (`demo_baseline` + `F_LATE_DEMO` 5 guests, 40 frozen): 15/15 runs (5 seeds × 3 flavors) `hv=0`, `mv=4` (inside `3..8`), `frz=0`, entire family cohesive at warm `T28`, `0.007s`!
  - T4 Conflict auto-apply: `heater_off`, `wc_shortage`, `cap_shortage` all re-solve to `hv=0` after applying #1 fix.
  - Golden snapshot (`tests/golden/baseline_golden.json`): **0.00 delta** vs v1 (`301.71 / 656.48 / 706.72`).
- **`local_api.py` fixes (`21:41 IST`, `lambdas` #62)**: initialized `request_id` before JSON parse + guarded `Content-Length`; re-staged `backend/dist_src/` (20 files, `731.3 KB`).
- **Frontend Matrix #12–#14 (`21:46 IST`, `fe-qa-2` #69 + `floorplan` #67 + `ui-shell` #68)**:
  - Vitest + Testing Library: **2/2 files, 15/15 passed** (`2.92s`).
  - Bundle budget: `index-BVqzfLOS.js` **`267,224 B` (`260.96 kB` raw / `78.31 kB` gzip)** <= `350 kB / 110 kB` PASS; `npm audit` **0 vulnerabilities**.
  - Playwright E2E (`1280x800` + `375x812`): **4/4 passed (`52.5s`)**, `added=+5`, **`moved_count=4`**, `frozen_moved_count=0`, CSV `405` rows, mobile `375/375` overflow-free, API-down Retry PASS.
  - `@axe-core/playwright` (5 screens): **0 critical, 0 serious, 0 moderate** on every screen (fixed `nested-interactive`, contiguous SVG `label-content-name-mismatch`, and `.btn:disabled` transition contrast!).
- **Solver Test Matrix #1–#5 (`21:52 IST`, `solver-matrix` #71)**: **57/57 passed (`43.92s`)**, `solver` coverage **`90%`**; 10k-move fuzz `max_cost_err=3.725e-09`, `max_delta_err=3.480e-09`, `max_hv_err=0`; Hypothesis 30/30 deterministic examples; Golden snapshot exact match; 12/12 scale matrix; T4 top-fix auto-apply 3/3 -> `hv=0`.
- **Unified Local Gate (`bash scripts/test_all.sh --with-audit --with-e2e`, `21:57 IST`)**: **EXIT 0 (`4m12s`)** — **ALL LOCAL HARDENING CHECKS PASSED**:
  - `pytest -v tests/ --cov=solver --cov=lambdas` (`COVERAGE_CORE=sysmon`): **78/78 passed (`94.78s`)**, **90% TOTAL coverage** (`4,993` stmts, `487` miss; `solver` 90%, `lambdas` 90% in #59).
  - `scripts/benchmark_solver.py`: `comfort` `10.24 -> 5.17 ms/1k` (`-49.5%`, `4.82` standalone), `20/20` feasible all 3 flavors, 12/12 scale matrix max `0.528s`, T3 repair 15/15 `hv=0, mv=4, frz=0, late=['T28']` (`0.007–0.010s`), T4 auto-apply 3/3 `hv=0`.
  - `stage_backend.py`: 20 files (`731.3 KB`), 0-byte `requirements.txt`.
  - `sam validate --lint --region ap-south-1`: valid SAM template (exit 0); `cfn-lint.exe backend/template.yaml`: exit 0 (fixed `cfn-lint` binary fallback in `scripts/test_all.sh` after run).
  - Security: `bandit -ll -q` OK (0 med/high), `pip-audit -r requirements-dev.txt` 0 vulns, `npm audit` 0 vulns, `git log -p --all` secret scan 0 hits, working-tree secret scan 0 hits.
  - Frontend: `tsc --noEmit` + `vite build` (`2.84s`), Vitest **15/15 passed (`3.36s`)**, bundle **`267,224 B` (`260.96 kB` raw / `78.31 kB` gzip)**, Playwright E2E **4/4 passed (`53.9s`)**, `@axe-core/playwright` **0 critical / 0 serious / 0 moderate** on all 5 screens.
- **Cut / Deferred (honest accounting)**:
  - Live Test #10 (AWS redeploy, cold/warm timings, 429, live CORS): blocked because `~/.aws` and `AWS*` env vars do not exist on this machine; fully scripted in `scripts/test_live.py` (`<= 30` requests) and documented in `HUMAN_TODO.md`.
  - Optional Test #15 (`mutmut` mutation testing on `solver/cost.py`): skipped (optional cap item; `cost.py` has 98% line coverage + 10k-move exact oracle fuzz).
  - `Lighthouse` CLI score: not installed; verified via `@axe-core/playwright` (0 critical/serious/moderate across 5 screens) + bundle budget check (`260.96 kB` raw / `78.31 kB` gzip).
  - `RepairResponse` HTTP envelope adds `mode`, `execution_arn`, `request_id` around the frozen `schemas/repair_io.schema.json` canonical subset (kept contract frozen deliberately without mutating v1 schemas).
