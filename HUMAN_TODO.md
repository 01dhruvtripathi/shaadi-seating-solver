# Human Action Checklist — Shaadi Seating Solver

Everything local on branch `hardening` is verified (**78/78 pytest**, `90%` coverage, `sam validate --lint` exit 0, `cfn-lint` exit 0, `bandit`/`pip-audit`/`npm audit` 0 findings, **15/15 Vitest**, **4/4 Playwright**, **0 critical/serious/moderate axe-core**). The steps below require **human credentials, browser OAuth, or account verification** that cannot be automated in this environment.

> **Target submission buffer:** Submit **before Sunday Dec 20, 10:00 PM IST (22:00 IST)** to leave a clean buffer before midnight.

---

## 1. Install & Configure AWS CLI / SAM CLI (`ap-south-1`)

`SAM CLI 1.175.0` is already installed on this machine (`C:\Program Files\Amazon\AWSSAMCLI\bin\sam.cmd`), while `aws` CLI and `~/.aws` credentials were not present.

- [ ] Verify/install AWS CLI:
  ```powershell
  aws --version
  sam --version

  # Install AWS CLI if missing
  winget install --id Amazon.AWSCLI -e
  ```
  *(Restart your terminal after installing so `PATH` refreshes.)*
- [ ] Configure credentials for **`ap-south-1` (Mumbai)** using **AWS IAM Identity Center (SSO)** or a **least-privilege IAM user** (never commit keys to git, never use root credentials):
  ```powershell
  # Recommended: SSO
  aws configure sso --profile shaadi

  # Or IAM access key profile
  aws configure
  # Default region name: ap-south-1
  # Default output format: json
  ```
- [ ] Verify active identity:
  ```powershell
  aws sts get-caller-identity --region ap-south-1
  ```

---

## 2. Set AWS Budgets Billing Alert (BEFORE Deploying)

- [ ] Open **AWS Console → Billing and Cost Management → Budgets → Create budget**.
- [ ] Create a **Zero spend budget** (alerts above `$0.01`) **or** a monthly **Cost budget** with a **$5** or **$10** threshold (80% & 100% email alerts).
- [ ] Confirm your email notification address and verify the budget shows active.

*(Stack sanity check: DynamoDB `PAY_PER_REQUEST`, zero NAT gateways, zero provisioned capacity, zero always-on compute, HTTP API burst `10` / rate `5` throttling, `SolveWorkerFunction` reserved concurrency `5`, 7-day CloudWatch Log retention with `IncludeExecutionData: false`.)*

---

## 3. Deploy SAM Backend (`ap-south-1`)

> **Important CORS change in v2:** `backend/template.yaml` replaced `AllowedOrigin="*"` with strict `AllowedOrigins` (`CommaDelimitedList`, defaulting to `http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173` — **never `*`**). After deploying Amplify in Step 4, **re-deploy passing `AMPLIFY_ORIGIN=<AmplifyUrl>`**!

### 3a. Initial Deploy

- [ ] **Git Bash / Bash** (recommended — uses [`scripts/deploy.sh`](scripts/deploy.sh) directly):
  ```bash
  bash scripts/deploy.sh
  ```
- [ ] **Or Windows PowerShell equivalent:**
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
  *(If `python3.12` is on your `PATH`, you can omit `--use-container`.)*
- [ ] Record all 4 CloudFormation outputs:
  - `ApiUrl`: `______________________________`
  - `StateMachineArn`: `______________________________`
  - `TableName`: `______________________________`
  - `StateMachineLogGroupName`: `______________________________`

---

## 4. Deploy Frontend via AWS Amplify Hosting & Lock CORS

- [ ] Ensure your GitHub repo is pushed and public (Step 6).
- [ ] Open **AWS Console → AWS Amplify → Create new app → Deploy from GitHub**.
- [ ] Authorize GitHub OAuth, select this repository and your main branch.
- [ ] Confirm Amplify detects [`frontend/amplify.yml`](frontend/amplify.yml) (`appRoot: frontend`, `baseDirectory: dist`).
- [ ] Add **Environment variable**:
  - Key: `VITE_API_URL`
  - Value: `<ApiUrl>` from Step 3a (no trailing slash)
- [ ] Save and trigger **Redeploy / Build** so Vite bakes `VITE_API_URL` into the bundle.
- [ ] Copy live Amplify URL: `______________________________`
- [ ] **REQUIRED in v2 — add your Amplify origin to backend CORS allowlist and redeploy:**
  ```bash
  AMPLIFY_ORIGIN="https://<your-branch>.<your-app-id>.amplifyapp.com" bash scripts/deploy.sh
  ```
  *(Without this step, browser calls from Amplify will be rejected by strict `AllowedOrigins` CORS!)*

---

## 5. Run Live Smoke Verification (Test #10 — Capped at <= 30 HTTP Requests)

Run [`scripts/test_live.py`](scripts/test_live.py) (covers `seed-demo`, `solve` ×3 cold+warm timings, `GET /plan`, `repair` late RSVP, `heater_off` conflict, bad input `400`, oversized `>256 KB` body `400`/`413`, allowed vs disallowed `Origin` CORS preflight, graceful `429` note, and optional Step Functions `describe-state-machine` metadata check):

```bash
# Via Makefile
make test-live \
  API_URL="<ApiUrl>" \
  ORIGIN="<AmplifyUrl>" \
  SFN_ARN="<StateMachineArn>"

# Or directly with Python
python scripts/test_live.py \
  --api-url "<ApiUrl>" \
  --origin "<AmplifyUrl>" \
  --sfn-arn "<StateMachineArn>" \
  --region ap-south-1
```

- [ ] Verify all checks report `[PASS]` (`<= 30` HTTP requests total), cold & warm solves finish `< 29s` (`hv = 0`), repair shows `moved_count <= 12` & `frozen_moved_count = 0`, allowed Origin echoes exact URL (not `*`), and disallowed Origin is denied.
- [ ] Open **CloudWatch Log Group** (`StateMachineLogGroupName`) and confirm Express execution log events with `request_id` appear (for the 2:20–2:50 segment of [DEMO.md](DEMO.md)).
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
- [ ] Run a quick browser check on `<AmplifyUrl>`: Baseline loads, `Solve Seating` succeeds, guest search `Chacha` highlights feud arc, `Heater Off · Infeasible` → `Apply Fix: Turn Heaters On` recovers, Freeze + `+ Late RSVP` (`F_LATE_DEMO`) shows `+5 Added / 4 Moved / 0 Frozen Moved` at warm `T28`, `Export CSV` downloads cleanly, `Print` renders cleanly.

---

## 6. Verify Student Status on AWS Builder Center & Public Repo

- [ ] Sign in to **AWS Builder Center** and confirm your **student verification** status is active for **Winter Hacks: WeMakeDevs x AWS Builder Center** eligibility.
- [ ] Confirm repo is **Public** on GitHub and contains zero tracked secrets:
  ```bash
  git ls-files | grep -E '(\.env$|samconfig\.toml$|dist_src/|\.pem$|\.key$)' || echo "Clean"
  ```
- [ ] Copy public GitHub Repo URL: `______________________________`

---

## 7. Record the 3-Minute Demo Video

- [ ] Follow the timed script and pre-recording checklist in [DEMO.md](DEMO.md) (`0:00–3:00`).
- [ ] Verify video plays cleanly in an incognito browser (Public / Unlisted) and is **<= 3:00**.
- [ ] Copy video URL: `______________________________`

---

## 8. Fill & Submit Winter Hacks Form

Submit **before Sunday Dec 20, 10:00 PM IST (22:00 IST)**.

- [ ] Project Name: **Shaadi Seating Solver**
- [ ] Public GitHub Repo URL: `______________________________`
- [ ] Live Demo URL (Amplify Hosting): `______________________________`
- [ ] 3-Minute Demo Video URL: `______________________________`
- [ ] AWS Builder Center profile / student email verified
- [ ] AWS services used: Amplify Hosting, HTTP API Gateway v2, AWS Lambda (Python 3.12), AWS Step Functions (Express), Amazon DynamoDB (on-demand single-table), Amazon CloudWatch Logs, AWS SAM (`ap-south-1`)
- [ ] Short summary highlights: 400-guest winter Indian wedding, 420 seats (40 main + 2 Reserve), physics warmth heatmap, deterministic explainable "Why here?", 3 plan flavors, 3-stage repair mode with frozen cards & cohesive ripple diff (`+5 / 4 moved / 0 frozen`), deterministic conflict explainer (`14` elders vs `0` non-draughty seats), 78/78 tests (`90%` coverage), 0 critical/serious axe-core issues.
- [ ] Click **Submit** and save confirmation screenshot/email.

---

## 9. Rollback & Post-Hackathon Teardown

### Rollback to v1 Baseline (only if an issue surfaces after deploy)
```bash
git checkout v1-baseline && bash scripts/deploy.sh
```

### Teardown (ONLY after judging officially ends!)
- [ ] Delete the SAM CloudFormation stack:
  ```bash
  sam delete --stack-name shaadi-seating-solver --region ap-south-1
  ```
- [ ] Delete the **AWS Amplify app** from **AWS Console → AWS Amplify**.
- [ ] Remove any leftover `aws-sam-cli-managed-default-samclisourcebucket-*` objects you no longer need and confirm CloudWatch log group cleanup.
- [ ] Confirm in **Billing and Cost Management** that zero paid resources remain active.
