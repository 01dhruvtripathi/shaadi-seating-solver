# Live Bug Hunt Log — Shaadi Seating Solver (`bughunt` → `v6-final`)

Started: `2026-12-20 10:46:29 +05:30` · Wrap-up target: `12:30 IST` · Hard stop: `13:00 IST`  
Branch: `bughunt` (from `master` at `v5-live-perf` = `17bb4a7bfa3e5c15f0ead5735ea898516524e237`)

## Budget Tracker
- **Live API requests (max 150):** Phase 0 = `0` API reqs (`21` static Amplify GETs)
- **Backend deploys (max 4):** `0 / 4`
- **Amplify deploys (max 4):** `0 / 4`

## Phase 0: Snapshot & Rollback Kit (`10:46:29 +05:30`)
- STS: `****3818` (`assumed-role/AccountFullAccessRole/...`), region `ap-south-1`, valid.
- Git: `master` == `origin/master` == `v5-live-perf^{commit}` == `17bb4a7bfa3e5c15f0ead5735ea898516524e237`; tag ref `e85f33a1a219938968b58ba0a90c9cfc44deeb30`.
- Stack `shaadi-seating-solver`: `CREATE_COMPLETE`. Exact params: `AllowedOrigins=http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173,https://main.d2q3i7xzaymsbe.amplifyapp.com`, `StageName=$default`, `EnableWarmer=true`, `SolveReservedConcurrency=0`.
- All 6 Lambdas share `CodeSha256=KBWkyvmG4TOKMF1LtaWAApEdLVXmtPcIRhrgMjzvkPE=` (`108,901 B`), `python3.12`.
- Amplify `d2q3i7xzaymsbe` / `main`: `ActiveJobId=0000000002` (`SUCCEED`, `12/20/2026 00:30:02–00:30:16`).
- Downloaded `21` live files → `rollback/frontend-live/` + `rollback/frontend-live.zip` (`187,130 B`, `sha256=9bf75c5b2fe14117ce6cab05cfa142a6969efbd0ff3402a46f06e50bd683e04f`).
- Wrote `ROLLBACK.md` (not executed).
- **Drift check (`10:47:26 +05:30`):**
  - Frontend: `Live count=21 Local count=21 only_live=[] only_local=[] SHA256 mismatches: 0` (`index-HaB1PEL0.js` `354,441 B`, `has_api=True`, `has_localhost_8787=False`).
  - Backend: `scripts/stage_backend.py` (`20` files, `783,793 B`) + `sam build` succeeded; downloaded live `ApiFunction` zip (`108,901 B`, `CodeSha256=KBWkyvmG4TOKMF1LtaWAApEdLVXmtPcIRhrgMjzvkPE=`) → **`live=20 build=20 only_live=[] only_build=[] diff_content=[]`** (zero drift!).

## Phase 1: Full Live Test Matrix (budget: max 97/150 API reqs)
- `auditor-s1`: Sections E & F (max 12 API reqs)
- `auditor-s2`: Sections C & D (max 40 API reqs)
- `auditor-s345`: Section H + GitHub fresh-clone test (0 API reqs)
- `win-qa`: Sections A, B, G (Playwright Chromium + Firefox/WebKit attempt + axe + Lighthouse, max 45 API reqs)

### Phase 1 Results (`10:56:32 +05:30`) — `84 / 150` live API requests used
- **Section C & D (`auditor-s2`, `36/40` reqs):** `0` P0, `0` P1, `2` P2 (`APP_VERSION="v4-win"`, `execution_arn` acct ID). Independent oracle `tools/independent_check.py`: **15/15** (`101..105` × 3 flavors) + **1/1** repair (`mv=4, frz=0, T28`) + **1/1** `heater_off` (`14/0`, `4` fixes) = **`0` mismatches**. Brief verified: `400` guests, `14/14` warm (`comfort`), `6/6` WC accessible (`seat_accounting_ok=True`), uncles `G001`/`G003` separated (`5/5` feuds apart). Browser CORS preflight: `amplify` & `localhost:5173` allowed, `evil.example` denied. Oversized `300 KB` & `5 MB`, `NaN`/`Infinity`, bad JSON/inputs → clean `400` (`0` 500s, `0` leaks).
- **Section E & F (`auditor-s1`, `8/12` reqs):** `0` P0, `0` P1, `4` P2 (`P2-E1` historical `GET ?version=1` guests, `P2-F1` Lambda log retention, `P2-F2` CORS `X-Request-Id`, `P2-F3` CSV formula leading space). Concurrent solve `v2`/`v3` clean; stale repair `v4` safe; `11/11` SFN Express `SUCCEEDED` (`0` failed); `3/3` CW alarms `OK`; dashboard OK; warmer `12/hr` baseline; 3h Lambdas `0` errors / `0` throttles; all 5 `customHttp.yml` security headers live; SPA fallback `200`; `0` secrets in 21 shipped files; all 8 IAM roles scoped; `0` XSS sinks.
- **Section A, B, G (`win-qa`, `40/45` reqs):** `43` checks (`39 PASS | 3 harness-FAIL | 1 Firefox UNKNOWN`), **WebKit `2336` PASS** (`hv=0`, `0` errors), **Lighthouse Desktop `100/100/100/100`**, **Mobile `83/100/100/100`**, **axe live `23/23` `0` crit / `0` ser / `0` mod**, `0` console/page/HTTP/mixed-content errors, `0` overflow at `375px` / `320px` / `200%` zoom. Reproduced `BUG-004` (`" =cmd..."` CSV bypass) & `BUG-011` (light-only palette).
- **Section H (`auditor-s345`, `0` reqs):** Fresh GitHub clone **ALL PASS** (`GET /health`, `seed-demo`, `solve hv=0`, `npm install`, `build`, `44/44` Vitest, `7/7` pytest smoke). `0` phantom AWS services; `147/147` doc links valid; `WRITEUP.md` `508` / `103` words. Found 3 P1 stale doc claims (`DEMO.md`, `FINAL_REPORT.md`, `JUDGES.md`) + P2 tag/timing/staging/concurrency-wording drift.

## Phase 2: Triage (`10:57 +05:30`)
- Wrote `BUGS.md`: `0` P0, `3` P1 (stale docs), `3` surgical fixable P2 (`BUG-004` CSV bypass, `BUG-005` `/health` version `v5-final`, `BUG-006` CORS `X-Request-Id`), `1` doc-alignment P2 (`BUG-008`), plus `BUG-007` and `BUG-009..015` recorded as Open Known Limitations.

## Phase 3: Surgical Fix Loop (`10:57–11:05 +05:30`)
- TDD RED confirmed on `csv.test.ts` (1 failed), `test_win_contract.py` (2 failed).
- Committed separately: `bae7b3e` (`BUG-004`), `1041b02` (`BUG-005`), `419b262` (`BUG-006`).
- Full `bash scripts/test_all.sh --with-audit --with-e2e`: **EXIT `0`** (`6m48s`) — `91/91` pytest (`139.57s`, `91%` cov), `20/20` feasible (`comfort` `0.171s`/`5.25 ms/1k`, `family` `0.141s`/`4.35`, `fewest` `0.099s`/`3.05`), scale `12/12` (`0.407–0.511s`), T3 `15/15`, T4 `3/3`, staging `20` files (`783,795 B`), `sam validate --lint` & `cfn-lint` PASS, `bandit -ll` OK, `pip-audit` clean, `44/44` Vitest (`4.01s`), entry `index-BvYlKeMW.js` (`346.12 / 102.94 kB`), `11/11` Playwright (`2.5m`), `22/22` axe (`0/0/0`).

## Phase 4a–4c: Live Deploy & Re-Verification (`11:05–11:09 +05:30`)
- **4a Backend (`1/4` deploys):** `sam deploy` reusing exact `AllowedOrigins`/`StageName`/`EnableWarmer`/`SolveReservedConcurrency=0` → **`UPDATE_COMPLETE`** (`2026-12-20 11:06 IST`). All 6 Lambdas `CodeSha256=tz4lRhZxs7r6X/m0ZZPejU5SUDGlKbvx4v2gWFsFF1c=` (`108,903 B`, `20/20` files match fresh `sam build`).
- **4b Amplify (`1/4` deploys):** Job **`3`** **`SUCCEED`** (`187,149 B` zip, `sha256=3429892db359b1eb4dacdbc30c10c25003031835db60742957786d7d1d5388d9`, **`21/21` live files SHA256 match local dist**, entry `index-ClKxx3Yi.js`).
- **4c Backend (`13` API reqs):** `GET /health` `200` (`version=v5-final`, `expose=x-request-id`), CORS preflight `amplify` (`acah=content-type,x-request-id`) & `localhost:5173` allowed, `evil.example` denied; `NaN` `400`, `nonexistent` `404`; baseline solve `hv=0/0/0` (`6.24s`), repair `mv=4, frz=0, hv=0` (`2.57s`), `heater_off` `14/0` + `4` fixes (`4.92s`); `independent_check.py` `3/3` flavors `ok=True / 0 violations`; alarms `3/3 OK`; post-deploy SFN logs `3/3 SUCCEEDED`.
- **4c Frontend (`win-qa`, `22` API reqs):** `13/13 PASS`, `0` console/page/HTTP errors, `API online` (`index-ClKxx3Yi.js`), `Why here?` `5/5`, `Compare` `16 vs 0`, `Late RSVP` `+5/4/0`, `Heater Off` + `Apply Fix`, Hindi persisted, `#judge` `6/6`, mobile `375/375`, **`BUG-004` live CSV OK**, **`BUG-006` browser `x-request-id` readable (`4ae40f4f-c7f7-4db1-9f0e-46728bfa6416`)**, **`8/8` live axe `0/0/0`**.
- **Grand total live API budget used:** **`119 / 150`** (`84` Phase 1 + `35` Phase 4c).
