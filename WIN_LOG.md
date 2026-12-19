# Shaadi Seating Solver — Phase 4 Winning Layer Log (`v4-win`)

Started: 2026-12-19 22:49:25 +05:30 (Hard freeze: Sunday Dec 20, 03:49:25 IST / 5h cap, well before 14:00 IST).
Resumed after quota reset: 2026-12-19 22:54:07 +05:30 (all models at 100% quota; `~/.aws` absent, W9 Bedrock stays skipped; `assets/architecture.svg` 17.9 kB and `frontend/src/data/offline_sample.json` 143.6 kB already on disk; `solver/` & `tests/golden/` 0 diff vs `v3-ux`).

## Precheck
- Base branch & tag: **`v3-ux`** (`7d7c95f`) verified on `master`.
- Working branch: **`win`** created from `v3-ux`.
- Solver files (`solver/*.py`) & `tests/golden/baseline_golden.json`: **UNTOUCHED** (verified zero diff on completion).
- AWS credentials (`~/.aws` / `AWS*` env vars): **absent** → live AWS deploy, EventBridge ping verification, and live Playwright run stay scripted in `scripts/test_live.py` + `HUMAN_TODO.md`.
- **W9 (Amazon Bedrock NL rules)**: **SKIPPED** per prompt rule (*"First verify model access exists in the account and region. If access is missing, log it and skip entirely."*). No AWS credentials/account access present locally.
- `ffmpeg` CLI: not on `PATH` (Playwright bundles its own internal ffmpeg for `.webm` recording, so per-scene clips output cleanly as `.webm` + `.srt` + `VOICEOVER.md` + `SHOTLIST.md`).
- `Lighthouse` CLI: not on `PATH` (will record `@axe-core/playwright` 0 serious/critical across all screens + bundle budget check).
- Frontend entry bundle baseline at `v3-ux`: **`325.78 kB` raw / `97.48 kB` gzip** (budget `<= 450 kB` raw).

## Verified AWS Pricing Sources (`ap-south-1` Mumbai, queried 2026-12-19)
*(Sources: AWS Lambda pricing, AWS Step Functions pricing, AWS API Gateway & DynamoDB pricing pages — every UI/README cost figure is explicitly labeled **"estimate"** with the formula shown!)*
- **AWS Lambda (x86_64, `ap-south-1`)**:
  - Requests: **`$0.20` per 1M requests** (`$0.0000002` / request)
  - Duration: **`$0.0000166667` per GB-second** (Free tier: 1M req + 400,000 GB-s/mo)
- **AWS Step Functions Express (`ap-south-1`)**:
  - Requests: **`$1.00` per 1M executions** (`$0.000001` / execution)
  - Duration (minimum 64 MB allocated, rounded to 100ms): **`$0.00001667` per GB-second** (`~$0.060` per GB-hour for first 1,000 GB-hours; no free tier on Express)
- **API Gateway HTTP API (`ap-south-1`)**: **`$1.00` per 1M request units** (512 KB increments; free tier 1M/mo first 12 months).
- **DynamoDB On-Demand (`ap-south-1`)**: **`$0.71` per 1M WRUs**, **`$0.1425` per 1M RRUs**, **`$0.285` per GB-month** (25 GB always-free storage).
- **Judging throttling worst-case calculation**: `ThrottlingRateLimit: 10 req/s`, `ThrottlingBurstLimit: 20`, `SolveReservedConcurrency: 5`. Even if completely saturated for 1 full hour of continuous demo traffic (`5` parallel `1769 MB` Solve containers = `8.64 GB` × `3,600 s` = `31,104 GB-s`), worst-case Lambda compute is `~$0.52` (outside free tier; `$0.00` within 400k GB-s/mo free tier). EventBridge warmer (`rate(5 min)`) = `8,640` pings/month → `< $0.002/mo` Lambda requests (free tier `$0.00`).

## Assumptions & Guardrails
1. **No invented stats**: every number in UI, `BENCHMARK.md`, `IMPACT.md`, `WRITEUP.md`, and `README.md` comes directly from measured commands or is explicitly labeled as an estimate/assumption (e.g., pricing formula estimate).
2. **EventBridge Scheduler warmer (`W5`)**: uses `AWS::Scheduler::Schedule` (`rate(5 minutes)`) targeting `ApiFunction` with `{"source":"eventbridge.warmer","rawPath":"/health","requestContext":{"http":{"method":"GET","path":"/health"}}}` — zero new AWS compute/VPC/NAT, gated by parameter `EnableWarmer` (`"true"|"false"`, default `"true"`), easy to disable with one parameter flip or console toggle.
3. **Judging throttling (`W5`)**: `ThrottlingRateLimit: 10`, `ThrottlingBurstLimit: 20`, `SolveReservedConcurrency: 5` (caps worst-case concurrent Lambda spend cleanly; exact formula logged in `WIN_LOG.md` & `README.md`).
4. **Offline fallback (`W5`)**: generated strictly by running the REAL `solver.anneal` + `explain` + `conflict` code on `data/demo_baseline.json` & `data/demo_heater_off.json` (`frontend/src/data/offline_sample.json`, lazy-loaded ONLY when API is unreachable!). Shows prominent `"Offline sample, not live"` banner and keeps read-only features working (never pretends to be live!).
5. **Ceremony table themes (`W4`)**: optional UI display labels (`Haldi`, `Mehendi`, `Sangeet`, `Baraat`, `Pheras`, `Vidaai`, `Reception`, etc.) always paired with table ID (`T01 · Haldi`, etc.), never altering backend IDs.
6. **Fresh clone test**: will `git clone` `win` into a temp folder, run README commands literally, verify local tests/build, and remove the temp folder afterwards.
7. **Deliberate Phase 4 contract-assertion updates**: updated `tests/test_ux_contract.py:613-614` (`ThrottlingBurstLimit=20`, `ThrottlingRateLimit=10` for W5 judging headroom) and `tests/test_matrix_backend.py:646-647` (HTTP envelope keys include additive `timings` and `aws_meta` for W2). `schemas/repair_io.schema.json` remains frozen & intact.

## Progress Log
- `22:56 IST` `win-backend-2` (#118): verified `GET /health`, EventBridge Scheduler warmer (`EnableWarmer`), CloudWatch dashboard/alarms, `20/10` throttling, ASL timing JSONPaths, `stage_backend.py` (`765.1 KB`), `cfn-lint` exit 0, `sam validate --lint` exit 0, backend contract pytest **33/33 passed (`76.31s`)**.
- `22:56 IST` `win-assets-2` (#119): verified `offline_sample.json` (`143,554 B` real solver output), `architecture.svg` (`17,900 B`, valid XML), naive baseline (**16 hard violations**: `elder_draughty: 7`, `feud: 3`, `wheelchair_inaccessible: 6`, `27/110` families split), `LICENSE`/`env.example`/`github-topics.txt`, plus 7 submission docs (`WRITEUP.md`: `517` words main `<600`, `103` bullets `<120`; `VOICEOVER.md`: `170s` / `2:50`, `372` words).
- `22:57 IST` `win-ui-2` (#121): wired `#judge`, `NotFoundView`, `api-status-chip`, lazy offline fallback (`"Offline sample, not live"`), `AwsPanel`, `ComparePanel`, `ImpactCard`, ceremony names, `ShortcutsModal`, solve-success pulse (`prefers-reduced-motion`). Fixed Hindi copy typos in `ImpactCard.tsx:28` & `ShortcutsModal.tsx:45`. Entry **`345.17 kB` raw / `102.67 kB` gzip**, lazy `offline_sample` `138.73 kB` raw / `18.72 kB` gzip, Vitest 34/34 pass.
- `22:59 IST` `win-docs` (#125): updated `README.md`, `DEMO.md`, `HUMAN_TODO.md`; markdown link check across 10 docs: `103` relative links, `0` broken, `0` stale `TODO`s. Caught `playwright.config.ts:55` `testMatch` missing `win.spec.ts` → fixed immediately by coordinator.
- `23:07 IST` `win-video` (#127): built `frontend/scripts/record_demo.mjs`; recorded 8 VP9 `1920×1080` `.webm` clips (`6.37 MB` total) + `assets/video/captions.srt` (`2,625 B`, verbatim `VOICEOVER.md`, `00:00:00 → 00:02:50`) + `cover-1280x720.png` (`605,138 B`), `desktop.png` (`314,748 B`), `mobile.png` (`79,839 B`).
- `23:13 IST` `win-qa` (#132) + `win-ui-2` (#131): caught & fixed 2 real axe findings (`PlaceCardsPreviewModal.tsx` `scrollable-region-focusable` serious + `App.tsx` `landmark-unique` moderate).
- `23:17 IST` Unified gate (`bash scripts/test_all.sh --with-audit --with-e2e`, `6m35s`): **EXIT 0** — **90/90** pytest (**91%** coverage, `5,303` stmts), `sam validate --lint` exit 0, `cfn-lint` exit 0, `bandit -ll` OK, `pip-audit` 0 vulns, `npm audit` 0 vulns, **44/44** Vitest (incl. `1,000/1,000` rule parity & `269/269` EN/HI parity), entry **`345.23 kB` raw / `102.74 kB` gzip**, **11/11** Playwright E2E (`1280×800` + `375×812`), **22/22** `@axe-core/playwright` screens (**0 critical / 0 serious / 0 moderate**).
- `solver/` & `tests/golden/`: **0 diff** vs `v3-ux`. Working-tree secret scan: **CLEAN**.
- `23:18 IST` **Fresh Clone Test** (`git clone --branch win` into `%TEMP%\shaadi-fresh-clone-win`, deleted after pass): **PASS (`39s`)** — pure-stdlib `py -3.12 -m backend.lambdas.local_api` `/health` `status=ok version=v4-win`, `/solve` `feasible=True best_flavor=comfort hv=0 total_ms=2348.16`, `npm ci && npm run build` (`2.67s`), Vitest **44/44 passed (`4.27s`)**, pytest smoke **7/7 passed (`4.62s`)**.
- `23:18 IST` Doc relative-link check (11 markdown docs): **`106` links checked, `0` broken**.
