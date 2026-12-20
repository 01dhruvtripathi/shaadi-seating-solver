# Live Bug Hunt, Fix & Sync Report — Shaadi Seating Solver (`v6-final`)

**Date:** `2026-12-20 11:09 +05:30` (finished well before `12:30 IST` wrap-up and `13:00 IST` hard stop)  
**Branch:** `bughunt` → `master`, tag **`v6-final`** (base `v5-live-perf` at `17bb4a7`)  
**Resource Budget Used:** **`119 / 150`** live API requests (`< 3 req/s`) · **`1 / 4`** backend deploys · **`1 / 4`** Amplify deploys

## 1. Verdict

**LIVE SYSTEM GOOD** — **`0` P0 defects, `0` open P1 defects.** All 3 P1 stale-doc defects (`BUG-001`..`BUG-003`) and 4 P2 code/infra/doc defects (`BUG-004`..`BUG-006`, `BUG-008`) were fixed with regression tests, deployed to `ap-south-1`, re-verified live (independent oracle `0` mismatches, Lighthouse `100` A11y / `100` Desktop Perf, axe `0` critical/serious/moderate), and synced cleanly across AWS, Amplify, GitHub, and docs.

## 2. Test Matrix Table (Sections A–H)

| Sec | Scope | Checks / Samples | Pass | Fail (Real) | Unknown | Real Measured Numbers |
|---|---|---:|---:|---:|---:|---|
| **A** | Live functional flows (`1920`, `1280`, `375`, WebKit) | `32` | `31` | `0` *(3 harness artifacts re-checked PASS)* | `1` *(Firefox)* | `Try demo`, `hv=0`, 3 flavors, `Why here?` `5/5`, `Compare` `16 vs 0`, `Late RSVP` `+5 / 4 moved / 0 frozen`, `Heater Off` `14` + `Apply Fix`, `#judge` `6/6`, Hindi persisted, `375/375` mobile, WebKit `PASS`; cached `firefox-1538` timed out `30s` (`UNKNOWN`) |
| **B** | Conditions (cold, dbl-click, 2 tabs, 3G, 500/429, offline, XSS, zoom, reduced-motion, keyboard) | `11` | `11` | `0` *(BUG-004 csv P2 fixed in Phase 3)* | `0` | `0` console/page/HTTP/mixed-content errors; `0` XSS execution; `320/320` & `200%` zoom `0` overflow; `API online` → offline banner → `Reconnect`; SPA deep link HTTP `200`; `BUG-004` fixed & re-verified live |
| **C** | Direct live backend adversarial (`curl`/Python) | `36` | `36` | `0` | `0` | `GET /health` `200` (`v5-final`, `expose=x-request-id`), CORS `amplify`+`localhost:5173` allowed / `evil.example` denied, `300 KB` & `5 MB` `400`, `NaN`/`Infinity`/`{bad`/empty `400`, neg age/dup IDs/`1001` guests `400`, injection round-trip `200` (`exact_match=True`), `0` 500s / `0` leaks |
| **D** | Independent oracle (`tools/independent_check.py`) on live API | `17` *(Ph1)* + `3` *(4c)* | `20` | `0` | `0` | `15/15` (`101..105` × 3 flavors) + `1/1` repair + `1/1` `heater_off` + `3/3` post-deploy `v2` = **`0` mismatches, `0` HV**. Brief verified: `400` guests, `14/14` warm (`comfort`), `6/6` WC accessible (`seat_accounting_ok=True`), `G001`/`G003` separated (`5/5` feuds apart) |
| **E** | State, persistence, SFN, CW alarms/metrics, warmer | `8` | `8` | `0` | `0` | Concurrent solve `v2`/`v3` clean; stale repair `v4` safe; `11/11` pre + `3/3` post-deploy Express SFN `SUCCEEDED`; `3/3` CW alarms `OK`; dashboard present; warmer `12/hr` baseline; 3h Lambdas `0` errors / `0` throttles |
| **F** | Security & compliance (headers, bundle, IAM, CORS, XSS/CSV) | `5` | `5` | `0` | `0` | All 5 `customHttp.yml` headers live; `0` secrets / `0` source maps / `0` private paths in `21` shipped files; all `8` IAM roles scoped; `0` XSS sinks; `csv.ts` whitespace/newline fix live verified |
| **G** | Live Accessibility & Performance (axe + Lighthouse `13.9.1`) | `23` *(Ph1)* + `8` *(4c)* + `2` *(LH)* | `33` | `0` | `0` | **axe live: `31/31` checks `0` critical / `0` serious / `0` moderate**; **LH Desktop: `100 / 100 / 100 / 100`** (`FCP 0.5s, LCP 0.5s, TBT 0ms, CLS 0.031`); **LH Mobile: `83 / 100 / 100 / 100`** (`FCP 1.6s, LCP 3.0s, TBT 410ms, CLS 0`) |
| **H** | Docs vs reality + fresh GitHub clone test | `147` links + `5` clone steps | `100%` | `0` *(3 P1 + 1 P2 docs fixed)* | `0` | `0` phantom AWS services; `147/147` links valid; `WRITEUP.md` `508` / `103` words; fresh clone `/health`, `seed-demo`, `solve hv=0`, `npm install/build`, `44/44` Vitest, `7/7` pytest smoke all **PASS** |

## 3. Bugs Table

| ID | Sev | Summary | Status | Commit | Regression Test |
|---|---|---|---|---|---|
| `BUG-001` | P1 | `DEMO.md` described `~2:25` pending clip instead of `video/final_submission.mp4` (`2:37.20`) | **FIXED** | Phase 4d docs commit | Doc check (`DEMO.md`) |
| `BUG-002` | P1 | `FINAL_REPORT.md` cited stale `v4-win` `captions.srt` (`2:50`) & pending video | **FIXED** | Phase 4d docs commit | Doc check (`FINAL_REPORT.md`) |
| `BUG-003` | P1 | `JUDGES.md` said GitHub public visibility was remaining & omitted `final_submission.mp4` | **FIXED** | Phase 4d docs commit | Doc check (`JUDGES.md`) |
| `BUG-004` | P2 | `frontend/src/utils/csv.ts:5` missed leading whitespace/newline before formula chars | **FIXED** (live verified) | `bae7b3e` | `csv.test.ts` (`G7`, `G8`, `G9`, `G10`) + live 4c |
| `BUG-005` | P2 | `backend/lambdas/common.py:37` `/health` returned stale `v4-win` | **FIXED** (live verified) | `1041b02` | `test_win_contract.py::test_health_endpoint_and_eventbridge_warmer_zero_ddb` + live `GET /health` |
| `BUG-006` | P2 | `backend/template.yaml` CORS omitted `X-Request-Id` in `AllowHeaders`/`ExposeHeaders` | **FIXED** (live verified) | `419b262` | `test_win_contract.py::test_template_w2_w5_resources_iam_and_lint` + live browser `fetch` |
| `BUG-008` | P2 | Tag/staging/concurrency/Lighthouse drift across `README.md`, `IMPACT.md`, `LIVE_REPORT.md`, `SUBMISSION_CHECKLIST.md` | **FIXED** | Phase 4d docs commit | Phase 4e grep / link check |
| `BUG-007` | P2 | `GET /plan/{id}?version=N` pairs historical assignments with mutable current `guests` | **OPEN** (Known Limitation) | — | — |
| `BUG-009` | P2 | 6 auto-created Lambda log groups lacked `retentionInDays` (SFN log group is `7` days) | **FIXED** (live `put-retention-policy` 7d, verified `7/7`) | AWS ops (`2026-12-20`) | `describe-log-groups` (`7/7` = `7` days) |
| `BUG-010` | P2 | `execution_arn` exposes 12-digit AWS account ID publicly (account IDs are not secrets) | **OPEN** (Known Limitation) | — | — |
| `BUG-011` | P2 | Light-only ivory theme (no dark-mode palette under `color-scheme: dark`) | **OPEN** (Known Limitation) | — | — |
| `BUG-012` | P2 | `AwsPanel.tsx` dead optional fields (`seeds`, `console_url`) & `1.8s` fallback when timings absent | **OPEN** (Known Limitation) | — | — |
| `BUG-013`..`015` | Info | `LateRsvpModal` max size `10`; minor `aria-allowed-role` hints (`0` crit/ser/mod); API GW default `404` omits `ACAO` | **OPEN** (Info / Expected) | — | — |

## 4. VIDEO IMPACT

**`VIDEO IMPACT: NONE — video/final_submission.mp4 does NOT need to be re-recorded.`**
- `BUG-004` (`csv.ts` escaping regex), `BUG-005` (`/health` JSON `version: "v5-final"`), and `BUG-006` (HTTP CORS `X-Request-Id` header) make **zero visible UI, copy, color, or layout changes**.
- Post-fix desktop screenshot `$env:TEMP\bughunt-4c\post-fix-desktop.png` confirmed identical maroon/marigold/ivory layout (`0` visual regressions).

## 5. SYNC PROOF Table

| Target | Exact Verification Command & Result |
|---|---|
| **AWS CloudFormation Stack** | `shaadi-seating-solver` (`ap-south-1`): **`UPDATE_COMPLETE`**, `30` resources; exact params reused (`AllowedOrigins=...https://main.d2q3i7xzaymsbe.amplifyapp.com`, `StageName=$default`, `EnableWarmer=true`, `SolveReservedConcurrency=0`) |
| **AWS Lambda Sync (`6/6`)** | `CodeSha256=tz4lRhZxs7r6X/m0ZZPejU5SUDGlKbvx4v2gWFsFF1c=` (`108,903 B`); downloaded live `ApiFunction` zip vs fresh `backend/.aws-sam/build/ApiFunction`: **`live=20 build=20 diff=0`** |
| **AWS Amplify Hosting** | App `d2q3i7xzaymsbe`, branch `main`, Job **`3`** **`SUCCEED`** (`187,149 B` zip, `sha256=3429892db359b1eb4dacdbc30c10c25003031835db60742957786d7d1d5388d9`); **`21/21` live files SHA256 match local `dist`** (`index-ClKxx3Yi.js`) |
| **Live API (`/health` + CORS)** | `GET /health` → **`200`**, `version: "v5-final"`, `Access-Control-Expose-Headers: x-request-id`; live browser `fetch` read `x-request-id: 4ae40f4f-c7f7-4db1-9f0e-46728bfa6416` |
| **Local Regression Gate** | `bash scripts/test_all.sh --with-audit --with-e2e`: exit **`0`** (`6m48s`) — **`91/91` pytest (`91%` cov)**, `20/20` feasible, `12/12` scale (`0.407–0.511s`), T3 `15/15`, T4 `3/3`, `sam validate --lint` + `cfn-lint` + `bandit -ll` + `pip-audit` clean, **`44/44` Vitest**, entry `index-BvYlKeMW.js` `346.12 / 102.94 kB`, **`11/11` Playwright E2E**, **`22/22` axe `0/0/0`** |
| **Docs Consistency** | Updated `DEMO.md`, `FINAL_REPORT.md`, `JUDGES.md`, `IMPACT.md`, `README.md`, `LIVE_REPORT.md`, `SUBMISSION_CHECKLIST.md`, `BUGS.md`; `WRITEUP.md` verified `< 600` main / `< 120` bullets; sole allowed unfilled slot: `<DEMO_VIDEO_URL_AFTER_RECORDING>` |
| **GitHub Push, Tag & Fresh Clone** | Verified in Phase 4e/4f immediately after committing this report (`bughunt` → `master`, tag `v6-final`, `git ls-remote origin`, HTTP `200`, fresh GitHub clone smoke — exact outputs reported in chat summary & `BUGHUNT_LOG.md`) |

## 6. Open Defects & Known Limitations

Zero P0 and zero open P1 defects. Open P2/Info items are documented in [`BUGS.md`](BUGS.md) and [`README.md`](README.md#honest-scope-notes--known-limitations): `BUG-007` (mutable guests on historical `GET /plan?version=N`), `BUG-010` (`execution_arn` account ID for console deep link), `BUG-011` (light-only palette), `BUG-012` (unused optional `AwsPanel` fields), `BUG-013` (`LateRsvpModal` max `10`), `BUG-014` (minor `aria-allowed-role` hints, `0` crit/ser/mod), `BUG-015` (API GW default route-miss `404`), and Firefox `UNKNOWN` (cached `firefox-1538` timeout). *(`BUG-009` closed post-audit: 7-day retention set on all 6 Lambda log groups + SFN.)*

## 7. Remaining Human Steps

1. Upload [`video/final_submission.mp4`](video/final_submission.mp4) (`2:37.20`) + [`video/final_submission_captions.srt`](video/final_submission_captions.srt) (YouTube Unlisted/Public or Loom), verify in incognito, and paste URL into submission form (and replace `<DEMO_VIDEO_URL_AFTER_RECORDING>` in `README.md` / `SUBMISSION_CHECKLIST.md` if desired).
2. Complete **AWS Builder Center student verification** (profile picture & bio), confirm solo/team state, and submit the Winter Hacks form before **Sunday Dec 20, 2026, midnight IST** (personal target 6:00 PM IST).
