# Live Release Report — Shaadi Seating Solver (`v5-live`)

**Date:** `2026-12-19 23:56 +05:30` (branch `live`, base `v4-audited` at `09fd3bc`)  
**Release Status:** **Offline Release Kit & Local Gate: PASS** · **Live AWS Deployment: BLOCKED** *(no `aws` CLI and no `~/.aws` / `AWS*` credentials on this machine)*

> No live URLs, ARNs, Amplify job IDs, or CloudWatch metrics were fabricated. Every number below comes from a command executed on this machine; every AWS-dependent item is explicitly marked `BLOCKED` and documented step-by-step in [HUMAN_TODO.md](HUMAN_TODO.md).

## 1. Live Deployment Summary

| Item | Value / Status | Reason / Evidence |
|---|---|---|
| AWS CLI (`aws`) | **BLOCKED** | Not found on `PATH` or `C:\Program Files\Amazon\AWSCLIV2\aws.exe` |
| AWS Credentials | **BLOCKED** | `USERPROFILE\.aws` absent; zero `AWS*` env vars set |
| Amplify App ID & URL | **BLOCKED** | Cannot run `aws amplify create-app` (`frontend/customHttp.yml` prepared offline) |
| API Gateway HTTP API URL | **BLOCKED** | `sam deploy` not run (`sam validate --lint` & `cfn-lint` passed locally) |
| Step Functions State Machine ARN | **BLOCKED** | Stack `shaadi-seating-solver` not deployed in `ap-south-1` |
| CloudFormation Stack Resources Count | **BLOCKED** | Stack not created |
| Live Tests (`make test-live`) | **BLOCKED** | No live API endpoint |
| Amplify Deployment Job ID | **BLOCKED** | Manual zip deploy documented in [HUMAN_TODO.md](HUMAN_TODO.md) |
| EventBridge 5-min Warmer Result | **BLOCKED** | `EnableWarmer` rule validated in `backend/template.yaml`, not deployed |
| Live Playwright E2E + axe | **BLOCKED** | Local Playwright E2E + axe passed (`11/11`, `22/22` `0` critical/serious) |
| Live Cold / Warm API Timings | **BLOCKED** | Not measured on AWS (local solver timings reported in Section 2) |
| `docs/step-functions-run.txt` | **BLOCKED** | Requires live `aws stepfunctions get-execution-history` |
| `git remote` / Push to GitHub | **BLOCKED** | `git remote -v` is empty; push steps listed in [HUMAN_TODO.md](HUMAN_TODO.md) |

## 2. Local Release Gate (`scripts/test_all.sh --with-audit --with-e2e`)

Executed on `2026-12-19` (`exit 0`, duration `6m11s`, Python `3.12.10`, Node `v24.18.1`, SAM CLI `1.175.0`).

| Check | Result | Real Measured Numbers |
|---|---|---|
| Python test suite (`pytest` + `--cov`) | **PASS** | `91/91` passed in `120.89s`; **`91%` total coverage** (`5,305` stmts, `493` missed) |
| Solver 20-seed benchmark (`comfort`) | **PASS** | `20/20` feasible; SA `mean=301.71` (`min=301.71`, `max=301.71`), `mean_t=0.427s`, `ms/1000=13.12` (vs greedy `632.37`, `-52.29%`; vs random `6,534,133.52`, `-99.9954%`) |
| Solver 20-seed benchmark (`family`) | **PASS** | `20/20` feasible; SA `mean=656.48`, `mean_t=0.364s`, `ms/1000=11.19` (vs random `6,551,382.41`, `-99.9900%`) |
| Solver 20-seed benchmark (`fewest_changes`) | **PASS** | `20/20` feasible; SA `mean=706.72`, `mean_t=0.104s`, `ms/1000=3.21` (vs random `6,535,822.12`, `-99.9892%`) |
| Scale matrix (`100–500` guests × cap `8/10/12`) | **PASS** | `12/12` passed, `0` hard violations, wall **`0.424–0.494s`** vs `9.0s` budget (`5.07–5.90 ms/1k` moves) |
| T3 Repair (`F_LATE_DEMO`, 5 guests, 40 frozen) | **PASS** | `5/5` seeds × `3/3` flavors: `hv=0`, `mv=4`, `frz=0`, Pooja at `T28 (warm)`, `0.007–0.008s` |
| T4 Conflict auto-apply verification | **PASS** | `heater_off` (`4` fixes), `wc_shortage` (`2` fixes), `cap_shortage` (`2` fixes) → re-solve `hv=0` |
| Backend Lambda staging (`scripts/stage_backend.py`) | **PASS** | `20` files staged (`765.4 KB`, `783,793 B`), stdlib-only |
| `sam validate --lint` & `cfn-lint` | **PASS** | Valid SAM template (`backend/template.yaml`) |
| `bandit -ll` & `pip-audit` | **PASS** | `bandit (-ll): OK`; `pip-audit: No known vulnerabilities found` |
| `npm --prefix frontend audit --audit-level=high` | **PASS** | `found 0 vulnerabilities` |
| Frontend unit tests (`vitest run --run`) | **PASS** | `6` files, **`44/44` passed** in `3.65s` |
| Production build (`tsc --noEmit && vite build`) | **PASS** | `1,610` modules, built in `2.38s` |
| Bundle budget (`check_bundle.mjs`) | **PASS** | Entry `index-BYvK8zYV.js`: **`354,407 B` (`346.10 kB` raw / `102.93 kB` gzip)** vs `450 / 110 kB` cap; `offline_sample` `138.73 kB` raw; total `19` chunks `619.79 kB` raw / `172.12 kB` gzip |
| Playwright E2E (desktop `1280×800` & mobile `375×812`) | **PASS** | **`11/11` passed** (`2.4m`); `0` horizontal overflow at `375px`; repair `mv=4, frz=0`; CSV `405` rows; naive `16` broken vs solver `0` |
| `axe-core` accessibility audits | **PASS** | **`22/22` screen/dialog audits**: **`0` critical, `0` serious** |
| Solver golden-contract diff vs `v4-audited` | **PASS** | `git diff v4-audited -- solver/ tests/golden/` = `0` lines changed |

## 3. Video Kit & Documentation Readiness

- **`Gyan.FFmpeg 9.1`** installed via `winget` (`exit 0`).
- **Master silent video:** [video/master_silent.mp4](video/master_silent.mp4) — `h264` (`yuv420p`), `1920×1080`, `25 fps`, **`124.64s` (`2:04.64`)**, **`7,365,518 B` (~`7.02 MiB`)**, `472,754 bps`, `moov` atom fast-start, `0` audio streams (strictly under the `3:00` limit).
- **Source clips (`assets/video/01..08.webm`):** `01=7.00s`, `02=14.44s`, `03=13.40s`, `04=12.08s`, `05=21.68s`, `06=16.24s`, `07=27.96s`, `08=11.84s` (local-API captures; re-record against Amplify URL after deploy).
- **Voiceover & captions:** [VOICEOVER.md](VOICEOVER.md) (`247` spoken words = **`118.9 wpm`**, every scene `<= 140 wpm`, says `"Over ninety automated tests"`, no fabricated narration audio) and [assets/video/captions.srt](assets/video/captions.srt) (`8` cues, `0` overlaps, ends `124.64s`, `1,900 B`).
- **Recording guide:** [RECORDING_GUIDE.md](RECORDING_GUIDE.md) covers Clipchamp / OBS voiceover recording and the manual ~20s AWS Step Functions console clip.
- **Writeup word counts:** [WRITEUP.md](WRITEUP.md) main body `570` words (`599` incl. headings, `< 600`), short bullet summary `109` words (`< 120`).
- **Release helpers created offline:** [scripts/teardown.sh](scripts/teardown.sh) (interactive `DELETE` prompt, **not executed**), [frontend/customHttp.yml](frontend/customHttp.yml) (Amplify security headers).
- **Fresh clone test & secret scan:** **PASS** — fresh `git clone --branch live` (temp dir deleted): `py -3.12 -m backend.lambdas.local_api --port 8791` → `GET /health` `200 ok`, `POST /events/seed-demo` (`demo-baseline`), `POST /solve` (`feasible=True, comfort_hv=0, 2023 ms`); `npm install` (`159` pkgs, `8s`), `npm run build` (`2.51s`), `vitest` `44/44` (`4.21s`), `python -m pytest` smoke `7/7` (`4.39s`). Doc links `112/112` valid across 11 docs; secret scan `0` hits (`184` text files + `3,353,295` chars `git log -p --all`).

## 4. Estimated Worst-Case Cost at Configured Throttle (`ap-south-1`, Estimate Only)

Configuration in `backend/template.yaml`: `ThrottlingRateLimit: 10 req/s`, `ThrottlingBurstLimit: 20`, `SolveReservedConcurrency: 5` (`1769 MB`), `EnableWarmer=true` (`rate(5 minutes)`). Pricing reference (`ap-south-1`, queried `2026-12-19`, documented in `WIN_LOG.md`):

- **`SolveWorker` Lambda compute only** (`5` concurrent × `1769/1024 GB` × `3,600 s` × `$0.0000166667/GB-s`): **`~$0.518/hr`** max sustained outside free tier.
- **Total sustained `10 req/s` (`36,000 req/hr`)** (including API Gateway HTTP API, Step Functions Express transitions, Lambda invocations, `ApiFunction`, and DynamoDB on-demand writes/reads): **`~$0.94–$1.09/hr`** outside AWS Free Tier (**`$0.00`** within free tier allowances).
- **EventBridge Scheduler 5-min warmer:** `8,640` pings/month (`< $0.002/mo`, **`$0.00`** within free tier). Set `EnableWarmer=false` after judging or run [scripts/teardown.sh](scripts/teardown.sh).

## 5. Next Human Steps

See [HUMAN_TODO.md](HUMAN_TODO.md) for the exact ordered checklist (AWS CLI + credentials → Amplify app → SAM deploy `ap-south-1` → `make test-live` → `docs/step-functions-run.txt` → Amplify zip deploy → GitHub push → Builder Center student verification → 20s SFN clip → voiceover & upload → submit before Dec 20, 10:00 PM IST → `scripts/teardown.sh` after results).
