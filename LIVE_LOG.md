# Live Release Log — Shaadi Seating Solver (`live` → `v5-live`)

Started (offline run): `2026-12-19 23:48:18 +05:30`
Live deploy run: `2026-12-19T18:46:14Z` (`2026-12-20 00:16:14 +05:30`) → `2026-12-19T19:09:06Z` (`2026-12-20 00:39:06 +05:30`)

## PREFLIGHT Results (Live Deploy Session)
- `date` (UTC / IST): `2026-12-19T18:46:14Z` / `2026-12-20 00:16:14 +05:30`
- `git` baseline: `master` at `9729ec1` (`Merge branch 'live' (v5-live)`)
- `git remote`: target `https://github.com/01dhruvtripathi/shaadi-seating-solver` *(currently Private; configured for push + Public visibility with topics from `github-topics.txt` after verification)*
- `aws`: **`aws-cli/2.44.5`** (authenticated via `aws login`, profile `default`)
- AWS Account / Role / Region (masked): **`last4=3818`** (`****3818`, `AccountFullAccessRole`), region **`ap-south-1`** (Mumbai)
- `sam`: **`SAM CLI, version 1.175.0`**
- `python`: **`Python 3.12.10`** (`py -3.12`)
- `node` / `npm`: **`v24.18.1`** / **`11.16.0`**
- `ffmpeg`: **`Gyan.FFmpeg 9.1`** (installed via `winget` in the earlier offline run)

## AWS Live Deployment Status
- **Amplify App ID:** `d2q3i7xzaymsbe`
- **Amplify App Name / Branch:** `shaadi-seating-solver` / `main` (`PRODUCTION`, created `2026-12-19T18:46:28Z`)
- **AMPLIFY_ORIGIN:** `https://main.d2q3i7xzaymsbe.amplifyapp.com`
- **AMPLIFY_URL:** `https://main.d2q3i7xzaymsbe.amplifyapp.com`
- **SAM Stack:** `shaadi-seating-solver` (`ap-south-1`, `CREATE_COMPLETE`, **30** CloudFormation resources)
- **SAM Managed S3 Bucket (for teardown):** `aws-sam-cli-managed-default-samclisourcebucket-zu64l4zwwndo`
- **ApiUrl:** `https://m6olxubk19.execute-api.ap-south-1.amazonaws.com`
- **HealthUrl:** `https://m6olxubk19.execute-api.ap-south-1.amazonaws.com/health` (`HTTP 200`, `557.6 ms`, `warmer:false`, exact Amplify `ACAO`)
- **StateMachineArn (redacted):** `arn:aws:states:ap-south-1:<ACCOUNT_ID>:stateMachine:SeatingStateMachine-JuGQzEo8Ldy6` (`ACTIVE`, `EXPRESS`, `logLevel=ALL`, `IncludeExecutionData=false`)
- **TableName:** `shaadi-seating-solver-SeatingTable-TKTXNDJBYEDK` (`ACTIVE`, `PAY_PER_REQUEST`, `SSE: ENABLED`)
- **DashboardName:** `shaadi-seating-solver-dashboard` (`get-dashboard` verified, body len `2193`)
- **WarmerScheduleName:** `shaadi-seating-solver-api-warmer` (`ENABLED`, `rate(5 minutes)`, created `2026-12-19T18:53:36Z` / `2026-12-20T00:23:36+05:30`, `FlexibleTimeWindow=OFF`)
- **StateMachineLogGroupName:** `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow` (7-day retention)
- **Step 1 (Amplify App First):** **DONE** (`d2q3i7xzaymsbe`, `main`, SPA rewrite regex fixed + 5 custom security headers)
- **Step 2 (SAM Backend Deploy `ap-south-1`):** **DONE** (`SolveReservedConcurrency=0` due to new-account Lambda quota `ConcurrentExecutions: 10`; all 5 parallel Map seeds run in the 10 unreserved slots)
- **Step 3 (Live Backend Tests, SFN Evidence, EventBridge ≥10m Warmer, CW Dashboard/Alarms):** **DONE** (`scripts/test_live.py` **13/13**, `docs/step-functions-run.txt` **5/5** Express executions succeeded, EventBridge **3** fires / **0** target errors, 3/3 alarms `OK`)
- **Step 4 (Frontend Manual Zip Deploy to Amplify + SPA rewrite + customHttp headers):** **DONE** (Job `1` SUCCEED `18:54:59Z`; fixed MIME rewrite bug in Job `2` SUCCEED `19:00:24Z`; `frontend-dist.zip` deleted)
- **Step 5 (Live Playwright E2E + axe on Amplify URL):** **DONE** (`11/11` passed, `22/22` axe audits `0` critical / `0` serious / `0` moderate, mobile `375/375` zero overflow)
- **Step 6 (Live Video Kit):** **DONE** (`8` live `1920x1080` `.webm` clips, `video/master_silent.mp4` `125.36s` `7,631,623 B`, `VOICEOVER.md` `242` words / `115.8 wpm`, `assets/video/captions.srt` `8` cues `1,914 B`; manual 20s SFN console clip + voiceover + upload remain human steps in `HUMAN_TODO.md`)

## Key Live Outputs & Issues Fixed During Deploy
1. **New-account Lambda concurrency quota (`ConcurrentExecutions: 10`):** Attempt 1 with `SolveReservedConcurrency=5` failed because reserving 5 would drop `UnreservedConcurrentExecutions` below AWS's minimum of `10`, rolling back cleanly to `ROLLBACK_COMPLETE`. Approved fix: updated `backend/template.yaml` (`MinValue: 0`, kept `Default: 5`, added `HasReservedConcurrency` condition + `AWS::NoValue`) and `tests/test_win_contract.py` (`1 passed` incl. `cfn-lint` + `sam validate --lint`). Deleted `ROLLBACK_COMPLETE` stack and deployed with `SolveReservedConcurrency=0`.
2. **Amplify SPA rewrite MIME bug (caught by `@qa-video`):** Initial `/<*> -> /index.html (200)` rule rewrote `/assets/index-HaB1PEL0.js` and `.css` as `text/html` (`2254 B`), cached by CloudFront. Fixed to the official Amplify regex excluding static extensions (`</^[^.]+$|\.(?!(css|gif|ico|jpg|jpeg|js|mjs|png|txt|svg|woff|woff2|ttf|map|json|webp|webmanifest|xml)$)([^.]+$)/>` → `/index.html`, status `200`) and redeployed as Job `2` (`21` zip entries, `0` backslashes, `187,130 B`, `frontend-dist.zip` deleted).
3. **Lambda physical names:**
   - `ApiFunction`: `shaadi-seating-solver-ApiFunction-kjxYCMN7Hvzs`
   - `SolveWorkerFunction`: `shaadi-seating-solver-SolveWorkerFunction-3NGU8y0dno61`
   - `ValidateFunction`: `shaadi-seating-solver-ValidateFunction-xn5NTsfj0seA`
   - `PickBestFunction`: `shaadi-seating-solver-PickBestFunction-hb8Wk5GD0Xyd`
   - `SavePlanFunction`: `shaadi-seating-solver-SavePlanFunction-Pe5T4VZN2wUg`
   - `ExplainConflictFunction`: `shaadi-seating-solver-ExplainConflictFunction-MXfQoiyiKRBa`
4. **HTTP API `m6olxubk19` CORS & Throttling (`$default`):** `AllowOrigins` exact list = `localhost:4173`, `127.0.0.1:4173`, `localhost:5173`, `https://main.d2q3i7xzaymsbe.amplifyapp.com` (zero `*`); `ThrottlingRateLimit: 10`, `ThrottlingBurstLimit: 20`. *(Note: `scripts/test_live.py` prints a stale `[INFO]` comment `rate=5/burst=10`; actual deployed stage is `10/20`.)*
5. **Security headers verified live (Job `2`):** `strict-transport-security: max-age=31536000; includeSubDomains`, `x-content-type-options: nosniff`, `x-frame-options: DENY`, `referrer-policy: strict-origin-when-cross-origin`, `permissions-policy: camera=(), microphone=(), geolocation=()`.
6. **Remaining placeholders / pending items:** GitHub repo (`https://github.com/01dhruvtripathi/shaadi-seating-solver`) is currently Private and ready for push + Public visibility (do not mark pushed/Public until verified after push). Demo Video URL (`<DEMO_VIDEO_URL_AFTER_RECORDING>`) stays explicitly marked for human voiceover + upload. `docs/step-functions-run.txt` is intentionally gitignored (`.gitignore:41`) as a local redacted log.

## Command Log — Live Deploy Session (`2026-12-19 18:46–19:09 UTC`)
- `18:46:14Z` PREFLIGHT: `aws-cli/2.44.5`, `aws login` profile `default`, masked account `last4=3818` (`AccountFullAccessRole`), `ap-south-1`, `SAM CLI 1.175.0`, `Python 3.12.10`, `node v24.18.1`, `npm 11.16.0`.
- `18:46:28Z` `aws amplify create-app` (`shaadi-seating-solver` → `d2q3i7xzaymsbe`, branch `main`, `AMPLIFY_URL=https://main.d2q3i7xzaymsbe.amplifyapp.com`).
- `18:50:55Z` Fixed `backend/template.yaml` + `tests/test_win_contract.py` for quota-10 accounts (`SolveReservedConcurrency=0`), deleted Attempt 1 `ROLLBACK_COMPLETE` stack, ran `sam build`.
- `18:51:03Z–18:53:45Z` `sam deploy` (`shaadi-seating-solver`, `ap-south-1`, `SolveReservedConcurrency=0`, `AMPLIFY_ORIGIN=https://main.d2q3i7xzaymsbe.amplifyapp.com`) → `CREATE_COMPLETE` (**30** CFN resources; managed bucket `aws-sam-cli-managed-default-samclisourcebucket-zu64l4zwwndo`).
- `18:53:58Z–18:54:24Z` `scripts/test_live.py` → **13/13 passed** (`13/30` HTTP reqs): seed baseline `200` (`400` guests, `5` late_demo, `2.19s`); solve cold `200` (`v=1`, `comfort`, `hv=0`, `6.27s`); warm#1 `200` (`v=2`, `2.36s`); warm#2 `200` (`v=3`, `2.36s`); GET plan `200` (`0.64s`); repair `200` (`v=4`, `moved=4`, `frozen_moved=0`, `2.63s`); GET post-repair `200` (`405/405`, `0.67s`); seed heater_off `200` (`0.88s`); solve heater_off `200` (`feasible=False`, `fixes=4`, `4.98s`); bad input `400`; oversized `276,526 B` `400` (`PAYLOAD_TOO_LARGE`); OPTIONS allowed `204` (`ACAO=https://main.d2q3i7xzaymsbe.amplifyapp.com`); OPTIONS disallowed `204` (`ACAO=None`).
- `18:54:59Z` Amplify frontend build (`tsc --noEmit && vite build`, `2.50s`, `VITE_API_URL=https://m6olxubk19.execute-api.ap-south-1.amazonaws.com`, `dist/assets/index-HaB1PEL0.js` `354.44 kB` / `105.69 kB` gzip, CSS `34.58 kB`) & Job `1` `SUCCEED`.
- `18:55:05Z` Captured `docs/step-functions-run.txt` (`216,032 B`, **0** unredacted 12-digit IDs): `describe-state-machine` + CloudWatch Logs (`300` events, **5** unique Express executions, **5** started, **5** succeeded, **0** failed).
- `19:00:24Z` Fixed Amplify `customRules` SPA regex & redeployed Job `2` `SUCCEED` (`21` zip entries, `0` backslashes, `187,130 B`, `frontend-dist.zip` deleted). Verified live: `/` `200 text/html 2254 B`; `/assets/index-HaB1PEL0.js` `200 text/javascript 354441 B`; `/assets/index-BZShSdHY.css` `200 text/css 34581 B`; `/some-route` `200 text/html 2254 B`.
- `19:04:35Z` EventBridge Scheduler warmer check (`>= 10 min` after `18:53:36Z`): `AWS/Scheduler` `InvocationAttemptCount` (`default` group) = **3** fires (`18:54Z`: 1, `18:58Z`: 1, `19:03Z`: 1), `TargetErrorCount: []` (0 errors). Confirmed idle `ApiFunction` warmer invocation at `18:58:47Z` (`Duration: 2.42 ms`, `Billed: 3 ms`, `Max Memory: 101 MB`). CloudWatch `18:44:35Z..19:04:35Z`: `ApiFunction` `96` samples (13 avg `1655.2 ms` / 1 `2.42 ms` warmer / 82 avg `1190.8 ms`, `0` errors), `SolveWorkerFunction` `145` invocations (`25` avg `703.9 ms` + `120` avg `624.8 ms`, `0` errors), `AWS/ApiGateway` (`m6olxubk19`) `122` reqs (`14` + `108`, `0` `5xx`, `2` `4xx` intentional negative tests), `AWS/States` returned `0` datapoints for Express in this window. Alarms **3/3 `OK`** (`api-5xx`, `sfn-failed`, `solve-errors`).
- `~19:05Z` Live Playwright E2E + axe (`frontend/e2e/{app,ux,win}.spec.ts`, unmodified) against Amplify Job `2`: **11/11 passed** (`2.5m`, `workers: 1`, `retries: 0`), **22/22** axe audits (`0` critical / `0` serious / `0` moderate, `13` minor `aria-allowed-role` only, `9` screens clean), mobile `375/375` (`0px` overflow) across all 8 checks, `API online · \d+ms` chip visible, `#judge` `6/6 passed`, Late RSVP `+5 / mv=4 / frz=0`, Compare `16 vs 0`, CSV `405` rows.
- `~19:08Z` Live 1080p capture (`01..08.webm`, VP9 CRF 38, `1920x1080`, `25 fps`, total `6,610,497 B` / `6.30 MB`, sum `125.36s`), zero console/page/req/HTTP errors, zero offline banners, `API online` (`1617ms`–`3796ms`). Refreshed `assets/desktop.png` (`314,904 B`), `assets/cover-1280x720.png` (`605,144 B`), `assets/mobile.png` (`79,814 B`). Rebuilt `video/master_silent.mp4` (`libx264`, `yuv420p`, `1920x1080`, `25 fps`, `3134` frames, `125.360000s`, `7,631,623 B`, `487,021 bps`, `0` audio streams, `moov` faststart). Synced `VOICEOVER.md` (`242` words, `115.8 wpm`, max `128.8 wpm`, live URL in Scene 8) and `assets/video/captions.srt` (`8` cues, `0` overlaps, `1,914 B`, `00:00:00,000 --> 00:02:05,360`).

## Historical Offline Run (`2026-12-19 23:48–23:58 +05:30`, prior to `aws login`)
- `23:48 IST` Initial preflight on `v4-audited` (`09fd3bc`): branched `live`, `aws` missing, `~/.aws` absent, `sam 1.175.0`, `Python 3.12.10`, `node v24.18.1`, `npm 11.16.0`.
- `23:52 IST` Installed `Gyan.FFmpeg 9.1` via `winget`; built offline `video/master_silent.mp4` (`124.64s`, `7,365,518 B`, superseded by live `125.36s` build above).
- `23:56 IST` `bash scripts/test_all.sh --with-audit --with-e2e`: exit `0` (`6m11s`) — `91/91` pytest (`91%` cov), `44/44` Vitest, `11/11` local Playwright, `22/22` axe, `sam validate --lint` + `cfn-lint` + `bandit` + `pip-audit` + `npm audit` clean.
- `23:57–23:58 IST` Offline commit `e0f9c3c` + fresh-clone smoke (`local_api`, `npm run build`, `vitest 44/44`, `pytest` smoke `7/7`), merged to `master` as `9729ec1`.
