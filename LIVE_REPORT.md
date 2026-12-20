# Live Release Report — Shaadi Seating Solver (`v6-final`)

**Date:** `2026-12-20 11:09 +05:30` (branch `bughunt` → `master`, base `v5-live-perf` at `17bb4a7`)  
**Release Status:** **Live AWS Deploy (`ap-south-1`), Bug-Hunt Fixes (`BUG-004`/`BUG-005`/`BUG-006`), Independent Oracle, Lighthouse & Live E2E/Axe: PASS**

> Zero fabricated URLs, ARNs, Job IDs, or metrics. Account IDs are masked (`****3818` / `<ACCOUNT_ID>`). GitHub repo (`https://github.com/01dhruvtripathi/shaadi-seating-solver`) is **Public** (verified HTTP `200` unauthenticated on `2026-12-20`); Demo Video URL (pending upload of frame-locked [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4)) remains an explicit slot — see [HUMAN_TODO.md](HUMAN_TODO.md).

## 1. Live Deployment Summary (`ap-south-1` Mumbai)

| Item | Verified Value / Status | Evidence |
|---|---|---|
| AWS Auth & Region | **PASS** — `aws-cli/2.44.5`, `aws login` (`default`), `****3818` (`AccountFullAccessRole`), `ap-south-1` | Preflight `2026-12-19T18:46:14Z` |
| Amplify App & Branch | **PASS** — `shaadi-seating-solver`, App ID **`d2q3i7xzaymsbe`**, branch `main` (`PRODUCTION`) | Created `2026-12-19T18:46:28Z` |
| Live Amplify URL | **`https://main.d2q3i7xzaymsbe.amplifyapp.com`** (`#judge` fast-path ready) | Job **`3`** `SUCCEED` (`2026-12-20 11:06 IST`, `187,149 B` zip, `21/21` SHA256 match, `index-ClKxx3Yi.js`) |
| Amplify SPA Rewrite & Security Headers | **PASS** — fixed static-asset MIME bug via official SPA regex (`status: 200`); all 5 headers live | `/` `text/html 2254 B`, `.js` `text/javascript 354441 B`, `.css` `text/css 34581 B`, `/some-route` `text/html 2254 B`; HSTS, `nosniff`, `DENY`, `strict-origin-when-cross-origin`, `Permissions-Policy` |
| API Gateway HTTP API (`m6olxubk19`) | **`https://m6olxubk19.execute-api.ap-south-1.amazonaws.com`** (`/health` HTTP `200`, `version: "v5-final"`) | Stage `$default`, `ThrottlingRateLimit: 10`, `ThrottlingBurstLimit: 20`, strict `AllowOrigins` (zero `*`), `AllowHeaders`/`ExposeHeaders` incl. `X-Request-Id` |
| CloudFormation Stack | **PASS** — `shaadi-seating-solver`, **`UPDATE_COMPLETE`** (`2026-12-20 11:06 IST`), **30** resources | `SolveReservedConcurrency=0` (new-account Lambda quota `10`); `CodeSha256=tz4lRhZxs7r6X/m0ZZPejU5SUDGlKbvx4v2gWFsFF1c=` (`108,903 B`, `20/20` files match) |
| Step Functions State Machine | `arn:aws:states:ap-south-1:<ACCOUNT_ID>:stateMachine:SeatingStateMachine-JuGQzEo8Ldy6` | `ACTIVE`, `EXPRESS`, `logLevel=ALL`, `IncludeExecutionData=false` |
| DynamoDB Table | `shaadi-seating-solver-SeatingTable-TKTXNDJBYEDK` | `ACTIVE`, `PAY_PER_REQUEST`, `SSE: ENABLED` |
| CloudWatch Dashboard & Log Group | `shaadi-seating-solver-dashboard` (body len `2193`) · `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow` | `7`-day retention; `get-dashboard` verified |
| CloudWatch Alarms (`3/3`) | **`OK`** — `shaadi-seating-solver-api-5xx` (`>3`), `sfn-failed` (`>=1`), `solve-errors` (`>=2`) | `300s` period, `TreatMissingData: notBreaching` |
| EventBridge 5-min Warmer | **PASS** — `shaadi-seating-solver-api-warmer` (`ENABLED`, `rate(5 minutes)`, `FlexibleTimeWindow=OFF`) | `≥ 10 min` check (`19:04:35Z`): **3** fires (`18:54Z`, `18:58Z`, `19:03Z`), `0` target errors; idle `ApiFunction` hit at `18:58:47Z` (`2.42 ms`, `101 MB`) |
| Live Backend Smoke (`scripts/test_live.py`) | **PASS — 13/13** (`13/30` HTTP reqs, `18:53:58Z`..`18:54:24Z`) | Cold solve `6.27s` (`v=1, hv=0`), warm `2.36s` / `2.36s`, GET `0.64s`, repair `2.63s` (`mv=4, frz=0`), heater_off `4.98s` (`4` fixes), bad input `400`, oversized `276,526 B` `400`, CORS allowed/disallowed verified |
| Step Functions Evidence | **PASS** — [docs/step-functions-run.txt](docs/step-functions-run.txt) *(local redacted log, gitignored)* (`216,032 B`, **0** unredacted 12-digit IDs) | `describe-state-machine` + CloudWatch Logs (`300` events, **5/5** unique Express executions `SUCCEEDED`, `0` failed) |
| Live CloudWatch Metrics (`18:44:35Z..19:04:35Z`) | **PASS** — `0` Lambda errors, `0` API `5xx` | `ApiFunction` `96` samples (avg `1655.2 ms` / `2.42 ms` warmer / `1190.8 ms`); `SolveWorkerFunction` `145` inv (`703.9 ms` / `624.8 ms`); API `122` reqs (`0` `5xx`, `2` intentional `4xx`) |
| Live Playwright E2E + Axe | **PASS — 11/11** (`2.5m`), **22/22** axe (`0` crit / `0` ser / `0` mod) | `API online · \d+ms`, `#judge` `6/6`, Late RSVP `+5 / mv=4 / frz=0`, Compare `16 vs 0`, CSV `405` rows, mobile `375/375` zero overflow |
| `git remote` / GitHub Push | **PASS (Public)** — `https://github.com/01dhruvtripathi/shaadi-seating-solver` | Unauthenticated HTTPS `HEAD`/`GET` → HTTP **`200`** (`master` pushed, tags incl. `v5-live-deployed`) |
| Narrated Video & SFN Clip | **PASS (ready to upload)** — [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) (`2:53.90`, `16.60 MiB`, `30 fps`, `en-IN-PrabhatNeural`, `30/30` cues locked, ARN `<REDACTED>`) + [`video/v2/final_submission_v2.srt`](video/v2/final_submission_v2.srt) (`39` cues); legacy v1 fallback at `video/final_submission.mp4` | Upload pending — `<DEMO_VIDEO_URL_AFTER_RECORDING>` slot in `README.md` & `SUBMISSION_CHECKLIST.md`; full audit in [`VIDEO_REPORT.md`](VIDEO_REPORT.md) |
| Bug Hunt (`2026-12-20`, [BUGHUNT_REPORT.md](BUGHUNT_REPORT.md)) | **PASS — `0` P0, `0` open P1** (`119/150` reqs, `1/4` backend + `1/4` Amplify deploys) | Fixed `BUG-004` (CSV whitespace/newline formula escape), `BUG-005` (`/health` `v5-final`), `BUG-006` (CORS `X-Request-Id`), docs synced; Lighthouse Desktop **`100/100/100/100`**, Mobile **`83/100/100/100`**; live axe `23/23` + `8/8` (`0/0/0`) |

> **New-account quota adjustment:** Account `****3818` starts with Lambda `ConcurrentExecutions: 10` (`UnreservedConcurrentExecutions: 10` minimum). Attempt 1 (`SolveReservedConcurrency=5`) rolled back cleanly. `backend/template.yaml` now uses `MinValue: 0` (keeping `Default: 5`), condition `HasReservedConcurrency`, and `AWS::NoValue`, validated by `tests/test_win_contract.py` (`1 passed` incl. `cfn-lint` + `sam validate --lint`). Deployed with `SolveReservedConcurrency=0`, allowing all 5 parallel `SolveMap` seeds to run inside the 10 unreserved slots.

> **Express SFN history note:** AWS Step Functions does not expose `DescribeExecution`/`GetExecutionHistory` for `EXPRESS` workflows; full state transitions are logged to `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow` and captured in [docs/step-functions-run.txt](docs/step-functions-run.txt) *(local redacted log, gitignored)*. Similarly, `AWS/States` `Executions*`/`ExecutionTime` returned `0` datapoints for Express in the 20-minute metrics window.

## 2. Live Frontend Build, E2E & Video Kit

- **Live production build (`VITE_API_URL=https://m6olxubk19.execute-api.ap-south-1.amazonaws.com`):** `tsc --noEmit && vite build` (`2.50s`), entry `dist/assets/index-HaB1PEL0.js` (`354,441 B` / `354.44 kB` / `105.69 kB` gzip; CSS `34,581 B` / `34.58 kB`). `frontend-dist.zip` deleted after upload.
- **Zero-error live captures (all 10: desktop PNG, mobile PNG, `01..08.webm`):** `API online` confirmed (`1617ms`–`3796ms`), `0` offline banners, `consoleErr=0`, `pageErr=0`, `reqFail=0`, `httpErr=0`, zero localhost origins.
- **Refreshed live screenshots:** [assets/desktop.png](assets/desktop.png) (`1280×800`, `314,904 B`), [assets/cover-1280x720.png](assets/cover-1280x720.png) (`1280×720`, `605,144 B`), [assets/mobile.png](assets/mobile.png) (`375×812`, `79,814 B`).
- **Live silent master video:** [video/master_silent.mp4](video/master_silent.mp4) — `h264` (`yuv420p`), `1920×1080`, `25 fps`, `3,134` frames, **`125.360000s` (`2:05.36`)**, **`7,631,623 B` (`7.28 MB`)**, `487,021 bps`, **`0` audio streams**, `moov` faststart in first 4 KB (`Gyan.FFmpeg 9.1`).
- **Live source clips (`assets/video/01..08.webm`, VP9 CRF 38, `1920×1080`, `25 fps`, `6,610,497 B` / `6.30 MB`):** `01=8.60s`, `02=13.04s`, `03=13.00s`, `04=11.84s`, `05=18.16s`, `06=19.12s`, `07=28.28s`, `08=13.32s`.
- **Voiceover & captions:** [VOICEOVER.md](VOICEOVER.md) (**`242` words**, **`115.8 wpm`**, max scene **`128.8 wpm`** `<= 140`, live URL in Scene 8) and [assets/video/captions.srt](assets/video/captions.srt) (`8` cues, `0` overlaps, `0` gaps, `00:00:00,000 --> 00:02:05,360`, **`1,914 B`**).

## 3. Latest Local Release Gate (`scripts/test_all.sh --with-audit --with-e2e`, `2026-12-20 11:05 IST`)

Executed on `2026-12-20` on `bughunt` (prior to merge/tag `v6-final`, exit `0`, duration `6m48s`, Python `3.12.10`, Node `v24.18.1`, SAM CLI `1.175.0`):

| Check | Result | Real Measured Numbers |
|---|---|---|
| Python test suite (`pytest` + `--cov`) | **PASS** | `91/91` passed (`139.57s`), **`91%` coverage** (`5,305` stmts, `493` missed); golden snapshot unchanged |
| Solver 20-seed benchmark (`comfort` / `family` / `fewest_changes`) | **PASS** | `20/20` feasible each; `comfort` `301.71` (`0.171s`, `5.25 ms/1k`), `family` `656.48` (`0.141s`, `4.35 ms/1k`), `fewest_changes` `706.72` (`0.099s`, `3.05 ms/1k`) |
| Scale matrix (`100–500` × cap `8/10/12`) & T3/T4 | **PASS** | `12/12` (`0.407–0.511s ≤ 9.0s`); T3 `15/15` (`hv=0, mv=4, frz=0, T28, 7–8 ms`); T4 `3/3` → `hv=0` |
| Backend staging, IaC & security audits | **PASS** | `20` files (`783,795 B`, `765.4 KiB`), `sam validate --lint` + `cfn-lint`, `bandit -ll`, `pip-audit`, `npm audit` clean |
| Frontend unit tests (`vitest`), E2E, axe & bundle | **PASS** | `6` files, **`44/44`** (`4.01s`); local entry `index-BvYlKeMW.js` `346.12 kB` raw / `102.94 kB` gzip (`19` chunks `619.81 / 172.12 kB`); **`11/11` Playwright E2E** (`2.5m`), **`22/22` axe** (`0/0/0`) |
| Solver golden-contract diff | **PASS** | `0` lines changed in `solver/` or `tests/golden/` |

## 4. Estimated Worst-Case Cost (`ap-south-1`, Estimate Only)

- **Configured throttle:** `10 req/s` rate / `20` burst, `SolveWorkerFunction` (`1769 MB`, live deployed with `SolveReservedConcurrency=0` inside the account's `10` unreserved concurrency quota; template `Default: 5`), `EnableWarmer=true` (`rate(5 minutes)`).
- **`SolveWorker` compute (at 5 concurrent):** `5 × 1769/1024 GB × 3,600 s × $0.0000166667/GB-s = ~$0.518/hr` outside free tier.
- **Total sustained `10 req/s` (`36,000 req/hr`) worst-case:** **`~$0.94–$1.09/hr`** outside free tier (**`$0.00`** within free tier allowances).
- **EventBridge 5-min warmer:** `8,640` pings/month (`< $0.002/mo`, `$0.00` within free tier). Set `EnableWarmer=false` or run [scripts/teardown.sh](scripts/teardown.sh) after judging.

## 5. Remaining Human Steps

See [HUMAN_TODO.md](HUMAN_TODO.md): AWS Builder Center student verification (profile picture & bio) → AWS Budget alert (`BUDGETS_COUNT=0`) → watch/upload [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) + `final_submission_v2.srt` & fill `<DEMO_VIDEO_URL_AFTER_RECORDING>` → Winter Hacks form submission (target 6:00 PM IST, hard midnight IST) → post-judging teardown (`scripts/teardown.sh`, plus deleting SAM managed S3 bucket `aws-sam-cli-managed-default-samclisourcebucket-zu64l4zwwndo`).
