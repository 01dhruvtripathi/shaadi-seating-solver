# Shaadi Seating Solver — Final Report

Generated: 2026-12-19 IST (target submission buffer: **Sunday Dec 20, 2026, 10:00 PM IST**).

## Acceptance Test Matrix (All Measured in This Session)

| Acceptance Test | Command / Check Run | Result |
|---|---|---|
| Frozen schema contract & config budget | `python -m pytest tests/test_schema_contract.py -v` | **PASS** — 5/5 passed; `solve_budget_sec=9.0`, `per_flavor_budget_sec=3.0`, `py -3.12` import OK |
| Physical warmth formula & scenarios | `python -m pytest tests/test_warmth.py -v` | **PASS** — 7/7 passed; baseline: 4 warm (40 seats), 19 neutral (190), 19 draughty (190); heater-off: 0 warm, 0 neutral, 42 draughty |
| Incremental delta vs oracle fuzz | `python -m pytest tests/test_cost_incremental.py -v` | **PASS** — 3/3 passed; 5,500 random moves w/ 40 frozen: `max_cost_err=0.000e+00`, `max_delta_err=3.551e-09` (tol `1e-5`); WC 2+6=10/10 boundary & frozen family block verified |
| 400-guest baseline, 5 seeds deterministic, budget <=9s/3s, reasons | `python -m pytest tests/test_solver_acceptance.py -v` | **PASS** — 2/2 passed; `hv=0` on all 5 seeds × 3 flavors; Py 3.10.11 wall `2.334s–2.479s`/seed (Py 3.12.10 `2.083s`); 3 distinct flavor plans (`comfort=301.71`, `family=656.48`, `fewest_changes=706.72`); 400/400 guests have non-empty reasons |
| Repair mode (family of 5, 40 frozen) | `python -m pytest tests/test_repair_acceptance.py -v` | **PASS** — 1/1 passed; `hv=0`, `frozen_moved=0`, `fewest_changes` `moved_count=0` (`<=12`, `0.537s`), `comfort`/`family` `moved_count=4` |
| Heater-off conflict explainer | `python -m pytest tests/test_conflict_explainer.py -v` | **PASS** — 3/3 passed; `hv=14`, `feasible=False`, summary contains exact `"14"` and `"0"`, 2 conflicts, **4** ranked concrete fixes |
| SFN 256 KB & DynamoDB 400 KB payload limits | `python -m pytest tests/test_payload_sizes.py -v` | **PASS** — 2/2 passed; Express SFN Map + compact meta `59,403 B / 262,144 B` (22.7%); largest DynamoDB item `86,941 B / 409,600 B` (21.2%) |
| Backend Lambda handlers & local API mirror | `python -m pytest tests/test_backend_handlers.py -v` | **PASS** — 7/7 passed (`BOTO3_LOADED: False`); 5-seed solve `8.944s`, repair `8.019s` (`moved_count=1`, `frozen_moved=0`), heater-off `2.511s` (`fixes=4`), CORS + Decimal + secret-redacting logger verified |
| Full pytest suite (post-P4 `explain.py` edit) | `python -m pytest -v tests/` | **PASS** — **30/30 passed in 69.93s** |
| SAM template & lint validation | `sam validate --lint --template-file backend/template.yaml --region ap-south-1` | **PASS** — exit 0, valid SAM template (`SAM CLI 1.175.0`) |
| SAM Python 3.12 native build | `py -3.12 scripts/stage_backend.py && sam build --template-file backend/template.yaml` | **PASS** — staged 20 files (`659.7 KB`, 0-byte `requirements.txt`); `Build Succeeded` (native `python3.12`, no Docker/layers) |
| Frontend typecheck & production build | `cd frontend && npx tsc --noEmit && npm run build` | **PASS** — exit 0 in `2.15s` (`dist/assets/index-Ab1oKvu7.js` `256.59 kB / 76.21 kB gzip`, `index-T-ye0tpL.css` `14.34 kB / 3.69 kB gzip`) |
| Browser QA (all flows + responsive + P4 polish) | Browser subagent on `http://127.0.0.1:4173/` backed by real `local_api.py` `:8787` | **PASS** — initial 8/8 flows PASS (`1440×900`, `768×1024`, `390×844`), polish re-check 5/5 PASS (no overlap on `D1`, live `400 -> 405` header, sticky modal buttons above fold, real names in `"Why here?"`, `+5 Added / 0 Moved / 0 Frozen Moved / 14 Frozen`), **0 console errors, 0 failed HTTP requests** |
| Live AWS deploy, `curl` routes, `start-sync-execution` | Checked `~/.aws` and `AWS*` env vars | **BLOCKED (human creds missing)** — no `~/.aws` dir and no `AWS*` env vars on this machine; exact steps in [HUMAN_TODO.md](HUMAN_TODO.md) |
| AWS Amplify Hosting deploy | GitHub OAuth + AWS account required | **BLOCKED (human action)** — `frontend/amplify.yml` ready; exact steps in [HUMAN_TODO.md](HUMAN_TODO.md) |
| Secret scan | PowerShell regex scan (`AKIA*`, `ASIA*`, `aws_secret_access_key`, private keys) | **PASS** — `Secret scan: CLEAN` |

## Live Endpoints & ARNs
- **Live API URL**: *Not yet deployed — blocked on local AWS credentials (`ap-south-1`).*
- **Step Functions State Machine ARN**: *Not yet deployed — see [HUMAN_TODO.md](HUMAN_TODO.md) Step 3.*
- **Amplify URL**: *Not yet deployed — see [HUMAN_TODO.md](HUMAN_TODO.md) Step 4.*
- **Local verified endpoints**: `http://127.0.0.1:4173/` (Vite production preview) + `http://127.0.0.1:8787` (`py -3.12 -m backend.lambdas.local_api --port 8787`, real solver & handler pipeline).

## Cuts & Design Adjustments
- **Optional cuts deferred (none from core quality)**: Auth/Cognito, drag-drop table editing, PDF export, natural-language rules / Bedrock flag.
- **Arithmetic adjustment (documented transparently)**: 400 guests + 6 wheelchair extra seats = 406 seat-equivalents (+5 late RSVP = 411). To keep capacity mathematically feasible while preserving table capacity 10, the demo venue has **40 main tables of 10 (`T01..T40`) + 2 clearly labeled Reserve tables of 10 (`T41`, `T42`) = 420 seats total**.
- **Determinism choice**: `solver/anneal.py` uses deterministic fixed iteration caps (`65,000` solve / `40,000` repair) plus an emergency wall-clock stop at `0.95 * per_flavor_budget_sec`, giving bit-for-bit reproducible seeds across runs and across Python 3.10 and 3.12.
- **Local concurrency note**: `local_api.py` runs 5 seeds in threads inside one Python process (GIL shared, so local runs show ~6.5–9.0s). On AWS Lambda each seed runs in its own isolated `1769 MB` container (~2.0s solver + SFN/API overhead).
- **Pre-existing non-blocking npm note**: `npm install` reported 2 default `vite`/`esbuild` audit advisories; not force-upgraded to avoid breaking semver.

## HUMAN_TODO.md Summary Checklist
Full copy-paste commands live in [HUMAN_TODO.md](HUMAN_TODO.md):
1. Configure AWS CLI (`ap-south-1`, SSO or least-privilege IAM — `SAM CLI 1.175.0` is already installed).
2. Set an AWS Budgets billing alert ($0.01 zero-spend or $5/$10 monthly).
3. Run `scripts/deploy.sh` (or PowerShell equivalent), then verify live `curl` routes (`POST /events/seed-demo`, `POST /solve` <30s, `POST /repair`, `GET /plan/{eventId}`, `OPTIONS` CORS check) and `aws stepfunctions start-sync-execution` timing.
4. Connect GitHub repo to AWS Amplify Hosting (`appRoot: frontend`, set `VITE_API_URL=<ApiUrl>`).
5. Verify student status on **AWS Builder Center**.
6. Confirm GitHub repo is **public** and secret-free.
7. Record the **3-minute demo video** following [DEMO.md](DEMO.md).
8. Fill Winter Hacks submission form fields and submit **before 10:00 PM IST, Sunday Dec 20, 2026**.

## How to Tear Down
```bash
sam delete --stack-name shaadi-seating-solver --region ap-south-1
```
*(Also delete the Amplify app from the AWS Amplify Console after judging if no longer needed.)*
