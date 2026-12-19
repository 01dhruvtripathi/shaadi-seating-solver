# Human Action Checklist — Shaadi Seating Solver (`v3-ux`)

Everything local on branch **`ux`** (`v3-ux`, rollback tags **`v2-hardened`** and **`v1-baseline`**) is verified: **86/86 pytest** (`91%` coverage), `sam validate --lint` exit 0, `cfn-lint` exit 0, `bandit`/`pip-audit`/`npm audit` 0 findings, **34/34 Vitest** (incl. **`1,000/1,000`** rule parity & **256/256** EN/HI parity), **7/7 Playwright E2E**, **14/14 axe-core screens** (`0/0/0` crit/ser/mod), and Round 2 browser usability **6/6 PASS**.

The steps below require **human credentials, browser OAuth, or account verification** that cannot be automated in this environment.

> **Target submission buffer:** Submit **before Sunday Dec 20, 10:00 PM IST (22:00 IST)** to leave a clean buffer before midnight.

---

## 1. Install & Configure AWS CLI / SAM CLI (`ap-south-1`)

`SAM CLI 1.175.0` is installed at `C:\Program Files\Amazon\AWSSAMCLI\bin\sam.cmd`; `aws` CLI and `~/.aws` credentials were not present on this machine.

- [ ] Verify/install AWS CLI:
  ```powershell
  aws --version
  sam --version
  winget install --id Amazon.AWSCLI -e
  ```
  *(Restart your terminal after installing so `PATH` refreshes.)*
- [ ] Configure credentials for **`ap-south-1` (Mumbai)** using **AWS IAM Identity Center (SSO)** or a **least-privilege IAM user** (never commit keys, never use root):
  ```powershell
  aws configure sso --profile shaadi
  # or: aws configure  (region: ap-south-1, format: json)
  aws sts get-caller-identity --region ap-south-1
  ```

---

## 2. Set AWS Budgets Billing Alert (BEFORE Deploying)

- [ ] Open **AWS Console → Billing and Cost Management → Budgets → Create budget**.
- [ ] Create a **Zero spend budget** (`>$0.01`) **or** a monthly **$5 / $10 Cost budget** (80% & 100% email alerts) and confirm your email.

*(Free-tier-friendly stack: DynamoDB `PAY_PER_REQUEST`, zero NAT gateways, zero always-on compute, HTTP API throttling `10/5`, `SolveWorkerFunction` reserved concurrency `5`, 7-day CloudWatch Log retention with `IncludeExecutionData: false`.)*

---

## 3. Deploy SAM Backend (`ap-south-1`)

> **Important CORS & route note (`v3-ux`):** `backend/template.yaml` now includes **5 routes** (`POST /events` added for custom/shared weddings) and strict **`AllowedOrigins`** (`CommaDelimitedList`, defaulting to `http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173` — **never `*`**). Re-deploy with `AMPLIFY_ORIGIN=<AmplifyUrl>` after Step 4!

- [ ] **Git Bash / Bash** (recommended):
  ```bash
  bash scripts/deploy.sh
  ```
- [ ] **Or PowerShell equivalent:**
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
    --parameter-overrides 'SolveReservedConcurrency=5' 'AllowedOrigins=http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173' 'StageName=$default'
  ```
- [ ] Record all 4 CloudFormation outputs:
  - `ApiUrl`: `______________________________`
  - `StateMachineArn`: `______________________________`
  - `TableName`: `______________________________`
  - `StateMachineLogGroupName`: `______________________________`

---

## 4. Deploy Frontend via AWS Amplify Hosting & Lock CORS

- [ ] Confirm GitHub repo is pushed and public (Step 6).
- [ ] Open **AWS Console → AWS Amplify → Create new app → Deploy from GitHub**, authorize OAuth, select this repo and branch (`master` after merge).
- [ ] Confirm [`frontend/amplify.yml`](frontend/amplify.yml) is detected (`appRoot: frontend`, `baseDirectory: dist`).
- [ ] Add Environment variable: **`VITE_API_URL`** = `<ApiUrl>` (no trailing slash), then trigger **Build/Redeploy**.
- [ ] Copy live Amplify URL: `______________________________`
- [ ] **REQUIRED — add Amplify origin to strict backend CORS and redeploy:**
  ```bash
  AMPLIFY_ORIGIN="https://<your-branch>.<your-app-id>.amplifyapp.com" bash scripts/deploy.sh
  ```

---

## 5. Run Live Smoke Verification (Test #10) & Check Against Live Amplify URL

- [ ] Run capped live smoke script (`<= 30` HTTP requests total — covers `seed-demo`, 3× `solve` cold+warm, `GET /plan`, `repair`, `heater_off`, bad `400`, oversized `>256 KB`, allowed vs disallowed CORS, `429` note, optional SFN metadata check):
  ```bash
  make test-live \
    API_URL="<ApiUrl>" \
    ORIGIN="<AmplifyUrl>" \
    SFN_ARN="<StateMachineArn>"

  # Or directly:
  python scripts/test_live.py \
    --api-url "<ApiUrl>" \
    --origin "<AmplifyUrl>" \
    --sfn-arn "<StateMachineArn>" \
    --region ap-south-1
  ```
- [ ] Verify `POST /events` custom share-link creation works against `<ApiUrl>` (create via **Import CSV** or **Guests & Rules** on `<AmplifyUrl>`, reload `?event=shaadi-...` to confirm persistence!).
- [ ] Re-verify the live **Amplify URL** in a browser (and optionally point Playwright at it for a quick sanity check): Welcome ribbon `Try the demo wedding` → `Solve Seating` → `Chacha` search/`Why here?` → `Heater Off` + `Apply Fix` → Freeze + `+ Late RSVP` (`+5 / 4 moved / 0 frozen` at `T28`) → `Re-solve around locked guests` (`0 locked moved`) → **EN/हिंदी** toggle → **`Place cards`** preview → **`Copy summary (WhatsApp)`** → **`Export CSV`**.
- [ ] Open **CloudWatch Log Group** (`StateMachineLogGroupName`) and confirm Express logs with `request_id` appear (for the 2:20–2:50 segment of [DEMO.md](DEMO.md)).
- [ ] Optional direct Express timing check:
  ```bash
  time aws stepfunctions start-sync-execution \
    --region ap-south-1 \
    --state-machine-arn "<StateMachineArn>" \
    --name "smoke-solve-$(date +%s)" \
    --input '{"mode":"solve","event_id":"demo-baseline","solve_budget_sec":9.0}' \
    --query '{status:status,error:error,startDate:startDate,stopDate:stopDate,output:output}' \
    --output json
  ```

---

## 6. Verify Student Status on AWS Builder Center & Public Repo

- [ ] Confirm **student verification** is active on **AWS Builder Center** (Winter Hacks eligibility).
- [ ] Confirm GitHub repo is **Public** and secret-free:
  ```bash
  git ls-files | grep -E '(\.env$|samconfig\.toml$|dist_src/|\.pem$|\.key$)' || echo "Clean"
  ```
- [ ] Copy public GitHub Repo URL: `______________________________`

---

## 7. Record the 3-Minute Demo Video

- [ ] Record following [DEMO.md](DEMO.md) (`0:00–3:00`; you can also trigger **`Play demo story`**!).
- [ ] Confirm video plays in incognito (Public/Unlisted) and is **<= 3:00**.
- [ ] Copy video URL: `______________________________`

---

## 8. Fill & Submit Winter Hacks Form

Submit **before Sunday Dec 20, 10:00 PM IST (22:00 IST)**.

- [ ] Project Name: **Shaadi Seating Solver**
- [ ] Public GitHub Repo URL / Live Amplify URL / 3-Minute Demo Video URL
- [ ] AWS Builder Center profile verified
- [ ] AWS services: Amplify Hosting, HTTP API Gateway v2, AWS Lambda (Python 3.12), AWS Step Functions (Express), Amazon DynamoDB (on-demand single-table), Amazon CloudWatch Logs, AWS SAM (`ap-south-1`)
- [ ] Highlights: 400 winter-wedding guests (420 seats incl. 2 Reserve tables), grandparents warm, wheelchairs by aisle, Chacha/Mama apart, late RSVP repair (`+5 / 4 moved / 0 frozen` at `T28`), CSV import + Keep-apart rules, EN/हिंदी toggle, shareable `?event=` links, Place cards preview, 86/86 tests (`91%` cov), 1,000/1,000 rule parity, 14/14 axe-core clean.
- [ ] Click **Submit** and save confirmation.

---

## 9. Rollback & Post-Hackathon Teardown

### Rollback (if ever needed after deploy)
```bash
git checkout v2-hardened && bash scripts/deploy.sh   # previous hardened release
# or:
git checkout v1-baseline && bash scripts/deploy.sh   # original v1 baseline
```

### Teardown (ONLY after judging officially ends!)
- [ ] `sam delete --stack-name shaadi-seating-solver --region ap-south-1`
- [ ] Delete the **AWS Amplify app** in AWS Console.
- [ ] Clean up any leftover `aws-sam-cli-managed-default-samclisourcebucket-*` objects and verify in Billing Console that zero paid resources remain active.
