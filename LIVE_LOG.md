# Live Release Log — Shaadi Seating Solver (`live` → `v5-live`)

Started: `2026-12-19 23:48:18 +05:30`

## PREFLIGHT Results
- `date`: `2026-12-19 23:48:18 +05:30`
- `git status`: clean on `master` at tag **`v4-audited`** (`09fd3bc`)
- Release branch created: **`live`** from `master` (`09fd3bc`)
- `git remote -v`: *(empty — no remote configured)*
- `python`: `Python 3.12.10` (`py -3.12`)
- `node`: `v24.18.1`
- `npm`: `11.16.0`
- `sam`: `C:\Program Files\Amazon\AWSSAMCLI\bin\sam.cmd` (`SAM CLI, version 1.175.0`)
- `aws`: **NOT FOUND** (checked `PATH` and `C:\Program Files\Amazon\AWSCLIV2\aws.exe`)
- Credentials check (names/paths only, zero secrets printed):
  - `USERPROFILE\.aws` exists: **`False`**
  - `AWS*` environment variable names: *(none)*
- `ffmpeg`: initially NOT FOUND on `PATH`; installed **`Gyan.FFmpeg 9.1`** via `winget` (`exit 0`, `3m14s`). Playwright cached `ffmpeg-1013` also present at `%LOCALAPPDATA%\ms-playwright\ffmpeg-1013\ffmpeg-win64.exe`.

## AWS Live Deployment Status
- **Amplify App ID:** `BLOCKED` *(no AWS CLI / credentials)*
- **Amplify Branch:** `main` *(planned, manual deploy without GitHub OAuth)*
- **AMPLIFY_ORIGIN:** `BLOCKED` *(fill after `aws amplify create-app`)*
- **Step 1 (Amplify App First):** `BLOCKED` — missing `aws` CLI & local AWS credentials
- **Step 2 (SAM Backend Deploy `ap-south-1`):** `BLOCKED` — missing `aws` CLI & local AWS credentials (local `sam validate --lint` and `cfn-lint` verified green)
- **Step 3 (Live Backend Tests, SFN History, EventBridge 10-min Warmer, CW Dashboard/Alarms):** `BLOCKED` — stack not deployed
- **Step 4 (Frontend Manual Zip Deploy to Amplify + SPA rewrite + customHttp headers):** `BLOCKED` — Amplify app not created (`frontend/customHttp.yml` prepared offline!)
- **Step 5 (Live Playwright E2E + axe on Amplify URL):** `BLOCKED` — no live Amplify URL (local E2E + axe verified green!)
- **Step 6 (Video Kit):** **OFFLINE COMPLETED** against local `1920x1080` clips (live re-record & manual 20s SFN console clip listed in `HUMAN_TODO.md`)

## Assumptions
1. No credentials exist anywhere on this machine; per PREFLIGHT rule #3, **all AWS steps are marked `BLOCKED`** and every offline deliverable is completed and verified cleanly.
2. Live URL, API URL, State Machine ARN, GitHub repo URL, and Video URL are kept as explicit slots — never fabricated.
3. `scripts/teardown.sh` is written for post-judging cleanup (reads `shaadi-seating-solver` and `AMPLIFY_APP_ID` from this file / env, requires interactive `DELETE` confirmation, **not executed**).
4. `frontend/customHttp.yml` adds baseline security headers (`HSTS`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`) without extra AWS services, ready for Amplify manual zip deploy.
5. Exact `assets/video/*.webm` durations probed via Playwright's `ffmpeg-1013` sum to **`124.64s` (`2:04.64`)**; `VOICEOVER.md` and `assets/video/captions.srt` are synced verbatim to those real durations (`<= 140 wpm` per scene) with `"over ninety automated tests"`.

## Command Log
- `23:48 IST` PREFLIGHT command: exit `0`, branch `live` created from `v4-audited` (`09fd3bc`), `aws` missing, `~/.aws` missing, `sam 1.175.0`, `Python 3.12.10`, `node v24.18.1`, `npm 11.16.0`.
- `23:49 IST` Clip duration probe (`ffmpeg-1013`): `01=7.00s, 02=14.44s, 03=13.40s, 04=12.08s, 05=21.68s, 06=16.24s, 07=27.96s, 08=11.84s` (total **`124.64s`**, all `vp9 1920x1080 25fps`).
- `23:52 IST` `Gyan.FFmpeg 9.1` installed via `winget`; concatenated 8 `assets/video/*.webm` clips into `video/master_silent.mp4` (`libx264`, `-preset medium -crf 26 -pix_fmt yuv420p -r 25 -movflags +faststart -an`, exit `0`, `19s`). `ffprobe`: `h264`, `1920x1080`, `25 fps`, `duration=124.640000s`, `size=7,365,518 B`, `bit_rate=472,754 bps`, `0` audio streams.
- `23:53 IST` `WRITEUP.md` word-count check: main body `570` words (`599` incl. headings `< 600`), short bullets `109` words (`< 120`). `git diff v4-audited -- solver/ tests/golden/`: `0` lines changed. `npm --prefix frontend audit --audit-level=high`: `found 0 vulnerabilities`.
- `23:56 IST` `bash scripts/test_all.sh --with-audit --with-e2e`: exit **`0`** (`6m11s`). `91/91` pytest (`91%` cov, `5,305` stmts, `120.89s`), `20/20` feasible on all 3 flavors, `12/12` scale matrix PASS (`<= 0.494s` wall vs `9.0s` budget), T3 repair `mv=4, frz=0, hv=0` (`T28`), T4 conflict top-fix auto-apply `3/3`, staging `20` files (`783,793 B`), `sam validate --lint` PASS, `cfn-lint` PASS, `bandit -ll` OK, `pip-audit` `No known vulnerabilities found`, `44/44` Vitest (`3.65s`), `vite build` (`2.38s`), entry `index-BYvK8zYV.js` `354,407 B` (`346.10 kB` raw / `102.93 kB` gzip), `11/11` Playwright E2E (`2.4m`), `22/22` axe checks `0` critical / `0` serious.
- `23:57 IST` Link check & secret scan: `112/112` relative links valid across 11 docs; secret scan `0` hits across `184` text files and `3,353,295` chars of `git log -p --all`. Committed `e0f9c3c` on `live`.
- `23:58 IST` Fresh-clone test (`git clone --branch live` into `%TEMP%`, deleted after): `py -3.12 -m backend.lambdas.local_api --port 8791` → `GET /health` `200 ok`, `POST /events/seed-demo` (`demo-baseline`), `POST /solve` (`feasible=True, comfort_hv=0, wall_ms=2023ms`); `npm install` (`159` pkgs, `8s`), `npm run build` (`2.51s`), `vitest` **`44/44`** (`4.21s`); `python -m pytest` smoke **`7/7`** (`4.39s`). *(Note: invoking bare `pytest.exe` without `python -m` omits CWD from `sys.path`; `README.md` uses `scripts/test_all.sh`.)*
