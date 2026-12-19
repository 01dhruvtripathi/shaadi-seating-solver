# Human Action Checklist — Shaadi Seating Solver (`v4-win`)

All steps below require **human AWS credentials, browser OAuth, account verification, or audio recording** that cannot be automated locally. For exact paste-ready form text and attachments, see [SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md).

> **Target submission deadline:** Submit **before Sunday Dec 20, 2026, 10:00 PM IST (22:00 IST)** to leave clean margin before midnight.

---

## 1. Configure AWS CLI Credentials (`ap-south-1`)

`SAM CLI 1.175.0` is installed at `C:\Program Files\Amazon\AWSSAMCLI\bin\sam.cmd`; `aws` CLI and `~/.aws` credentials were absent locally.

- [ ] Verify or install AWS CLI:
  ```powershell
  aws --version
  sam --version
  winget install --id Amazon.AWSCLI -e
  ```
  *(Restart your terminal after installing so `PATH` refreshes.)*
- [ ] Configure credentials for **`ap-south-1` (Mumbai)** using **IAM Identity Center (SSO)** or a **least-privilege IAM user** (never root, never commit keys):
  ```powershell
  aws configure sso --profile shaadi
  # or: aws configure  (region: ap-south-1, format: json)
  aws sts get-caller-identity --region ap-south-1
  ```

---

## 2. Create AWS Budgets Billing Alert (BEFORE Deploying)

- [ ] Open **AWS Console → Billing and Cost Management → Budgets → Create budget**.
- [ ] Create a **Zero spend budget** (`>$0.01`) **or** a monthly **$5 / $10 Cost budget** (80% & 100% email alerts) and confirm your email address.

*(Guardrails built into [`backend/template.yaml`](backend/template.yaml): HTTP API `10 req/s` / `20` burst throttling, `SolveReservedConcurrency: 5`, DynamoDB `PAY_PER_REQUEST`, zero NAT gateways, 7-day CloudWatch log retention with `IncludeExecutionData: false`. Estimated worst-case 1h saturated Lambda compute at concurrency `5`: `~$0.52` outside free tier, `$0.00` inside 400k GB-s/mo free tier.)*

---

## 3. Deploy SAM Backend (`ap-south-1`)

`backend/template.yaml` defines **6 HTTP routes** (`GET /health`, `POST /events`, `POST /events/seed-demo`, `POST /solve`, `POST /repair`, `GET /plan/{eventId}`), strict `AllowedOrigins` (never `*`), and **`EnableWarmer`** (`"true"|"false"`, default `"true"` for the 5-minute EventBridge Scheduler ping to `GET /health`).

- [ ] **Initial deploy (Bash / Git Bash):**
  ```bash
  bash scripts/deploy.sh
  ```
- [ ] **Or PowerShell equivalent (with explicit `EnableWarmer=true|false`):**
  ```powershell
  py -3.12 scripts/stage_backend.py
  sam validate --lint --template backend/template.yaml --region ap-south-1
  sam build --template backend/template.yaml --build-dir backend/.aws-sam/build --use-container
  sam deploy `
    --template-file backend/.aws-sam/build/template.yaml `
    --region ap-south-1 `
    --stack-name shaadi-seating-solver `
    --resolve-s3 `
    --capabilities CAPABILITY_IAM `
    --no-fail-on-empty-changeset `
    --parameter-overrides 'SolveReservedConcurrency=5' 'AllowedOrigins=http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173' 'StageName=$default' 'EnableWarmer=true'
  ```
- [ ] Record all CloudFormation outputs:
  - `ApiUrl`: `______________________________`
  - `HealthUrl`: `______________________________`
  - `DashboardName` (`shaadi-seating-solver-dashboard`): `______________________________`
  - `WarmerScheduleName` (`shaadi-seating-solver-api-warmer`, when `EnableWarmer=true`): `______________________________`
  - `StateMachineArn`: `______________________________`
  - `TableName`: `______________________________`
  - `StateMachineLogGroupName`: `______________________________`

---

## 4. Deploy Frontend on AWS Amplify Hosting & Redeploy Strict CORS

- [ ] Ensure the GitHub repo is pushed and **Public** (Step 7).
- [ ] Open **AWS Console → AWS Amplify → Create new app → Deploy from GitHub**, authorize OAuth, select branch `master` (merged from `win`, tagged `v4-win`).
- [ ] Confirm [`frontend/amplify.yml`](frontend/amplify.yml) is detected (`appRoot: frontend`, `baseDirectory: dist`).
- [ ] Set environment variable **`VITE_API_URL`** = `<ApiUrl>` (no trailing slash) and run the build.
- [ ] Copy live Amplify URL (`<AMPLIFY_URL_AFTER_DEPLOY>`): `______________________________`
- [ ] **REQUIRED — redeploy backend with strict `AMPLIFY_ORIGIN=<url>` (and toggle `EnableWarmer=true|false` if desired):**
  ```bash
  AMPLIFY_ORIGIN="<AMPLIFY_URL_AFTER_DEPLOY>" bash scripts/deploy.sh
  ```
  *(To disable the 5-minute warmer after judging starts/ends, redeploy via `sam deploy` with `EnableWarmer=false` — `scripts/deploy.sh` uses the template default `EnableWarmer=true`.)*

---

## 5. Verify Live Stack, Dashboard, Alarms, Warmer & Screenshots

- [ ] **Verify `GET /health`:**
  ```bash
  curl -i "<HealthUrl>"
  ```
  Confirm HTTP `200`, JSON health status, and zero DynamoDB latency overhead.
- [ ] **Verify EventBridge Scheduler 5-minute ping:** AWS Console → **EventBridge → Schedules → `shaadi-seating-solver-api-warmer`** (`State: ENABLED`, `rate(5 minutes)`), and confirm periodic invocations appear in CloudWatch `ApiFunction` metrics/logs.
- [ ] **Verify CloudWatch Dashboard & Alarms:** Open **CloudWatch → Dashboards → `ShaadiSeatingDashboard` / `shaadi-seating-solver-dashboard`** (4 widgets: Lambda Duration, Lambda Errors, Express Step Functions Executions, HTTP API 4xx/5xx/Latency) and verify alarms are `OK` (or `Insufficient data` before traffic):
  - `shaadi-seating-solver-api-5xx` (`5xx > 3` in 5m)
  - `shaadi-seating-solver-solve-errors` (`Errors >= 2` in 5m)
  - `shaadi-seating-solver-sfn-failed` (`ExecutionsFailed >= 1` in 5m)
- [ ] **Capture Step Functions Express execution graph screenshot:** Open **Step Functions Console (`ap-south-1`) → `SeatingStateMachine`** (definition graph + CloudWatch log snippet from `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow` showing `request_id`), save screenshot, and attach it at the screenshot comment slot in [`README.md`](README.md) and your submission.
- [ ] **Run capped live smoke test (`<= 30` HTTP requests):**
  ```bash
  make test-live API_URL="<ApiUrl>" ORIGIN="<AMPLIFY_URL_AFTER_DEPLOY>" SFN_ARN="<StateMachineArn>"
  ```
- [ ] **Run Playwright E2E / browser check against live Amplify URL:**
  - `frontend/playwright.config.ts` currently hardcodes local `http://127.0.0.1:4173` (and local `local_api.py` on `8787`), so after deploy either temporarily point a quick Playwright script at `<AMPLIFY_URL_AFTER_DEPLOY>` or walk through `<AMPLIFY_URL_AFTER_DEPLOY>#judge` manually: click **`Run all 6 proofs`**, verify header `API online · Xms`, `How this runs on AWS` stage timings + ARN link, `Compare with simple seating`, `Heater Off`, `Late RSVP` at `T28`, `POST /events` share link reload `?event=shaadi-...`, **EN/हिंदी**, **`Place cards`**, **`Copy summary (WhatsApp)`**, and **`Export CSV`**.
  - *(And you can run `BASE_URL="<AMPLIFY_URL_AFTER_DEPLOY>" API_URL="<ApiUrl>" node frontend/scripts/record_demo.mjs` against the live stack for fresh 1920×1080 clips + screenshots!)*

---

## 6. Record Voiceover & Upload Demo Video (`2:50`, `<= 3:00`)

- [ ] Follow [`VOICEOVER.md`](VOICEOVER.md) (**8 scenes, `2:50` / `170s`**) and [`SHOTLIST.md`](SHOTLIST.md) (1920×1080 manual clicks), **or** record voiceover on top of the generated clips and captions in `assets/video/` from `node frontend/scripts/record_demo.mjs` (see [`DEMO.md`](DEMO.md)).
- [ ] Confirm zero secrets, tokens, emails, or personal data appear on screen.
- [ ] Upload as **Public** or **Unlisted**, test opening in an **incognito** window, and replace `<DEMO_VIDEO_URL_AFTER_RECORDING>` in [`README.md`](README.md) and [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md).
- [ ] Video URL: `______________________________`

---

## 7. Builder Center Student Check, Public Repo & Final Submission

- [ ] **AWS Builder Center student check:** Confirm your student status badge is active for Winter Hacks eligibility.
- [ ] **Public GitHub repo:** Merge `win` → `master`, tag `v4-win`, confirm repo is **Public**, paste all 16 topics from [`github-topics.txt`](github-topics.txt), and verify no secrets/artifacts are tracked:
  ```bash
  git ls-files | grep -E '(\.env$|samconfig\.toml$|dist_src/|\.pem$|\.key$)' || echo "Clean"
  ```
- [ ] **Paste & attach per [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md):**
  - Paste **Main Writeup** (`536` words `< 600`) and **Short Bullet Version** (`103` words `< 120`) from [`WRITEUP.md`](WRITEUP.md)
  - Fill `<AMPLIFY_URL_AFTER_DEPLOY>`, `<AMPLIFY_URL_AFTER_DEPLOY>#judge`, `<DEMO_VIDEO_URL_AFTER_RECORDING>`, and public GitHub URL
  - Attach **`assets/cover-1280x720.png`**, **`assets/architecture.svg`**, **`assets/desktop.png`**, **`assets/mobile.png`**, and your **Step Functions Console screenshot**
- [ ] **Submit before Sunday Dec 20, 2026, 10:00 PM IST (22:00 IST)** and save the confirmation screenshot.

---

## 8. Rollback & Post-Judging Teardown

### Rollback (if ever needed after deploy)
```bash
git checkout v3-ux && bash scripts/deploy.sh         # previous UX release
# or:
git checkout v2-hardened && bash scripts/deploy.sh   # previous hardened release
git checkout v1-baseline && bash scripts/deploy.sh   # original v1 baseline
```

### Teardown (ONLY after judging officially ends)
- [ ] `sam delete --stack-name shaadi-seating-solver --region ap-south-1`
- [ ] Delete the **AWS Amplify app** in AWS Console.
- [ ] Remove any leftover `aws-sam-cli-managed-default-samclisourcebucket-*` objects and verify in Billing Console that zero paid resources remain active.
