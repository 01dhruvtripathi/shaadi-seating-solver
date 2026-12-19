# Human Action Checklist — Shaadi Seating Solver

Everything local (solver, demo data, pytest suite, pure-stdlib backend staging, `sam validate --lint`, `sam build` on Python 3.12, and React/Vite production build) is verified. The steps below require **human credentials, browser OAuth, or account verification** that cannot be automated in this environment.

> **Target submission buffer:** Submit **before Sunday Dec 20, 10:00 PM IST (22:00 IST)** to leave a clean buffer before midnight.

---

## 1. Install & Configure AWS CLI / SAM CLI (`ap-south-1`)

At startup, neither `aws` nor `sam` was on `PATH`, and no `~/.aws` directory or `AWS*` env vars existed. **SAM CLI `1.175.0` has since been installed via `winget` (`C:\Program Files\Amazon\AWSSAMCLI\bin\sam.cmd`), and `sam validate --lint` + `sam build` (Python 3.12) both passed locally.**

- [ ] Install AWS CLI (`sam` is already installed — restart terminal so `sam` is on `PATH`):
  ```powershell
  # Windows PowerShell (check first)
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

*(Sanity check: this stack uses DynamoDB `PAY_PER_REQUEST`, zero NAT gateways, zero provisioned capacity, zero always-on compute, HTTP API burst `10` / rate `5` throttling, `SolveWorkerFunction` reserved concurrency `5`, and 7-day CloudWatch Log retention with `IncludeExecutionData: false`.)*

---

## 3. Deploy & Verify SAM Backend (`ap-south-1`)

### 3a. Validate, Build & Deploy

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
    --parameter-overrides 'SolveReservedConcurrency=5' 'AllowedOrigin=*' 'StageName=$default'
  ```
  *(If `python3.12` is on your `PATH`, you can omit `--use-container`.)*
- [ ] Wait for CloudFormation deployment to reach `CREATE_COMPLETE` / `UPDATE_COMPLETE` and copy all 4 stack outputs:
  - `ApiUrl`: `______________________________`
  - `StateMachineArn`: `______________________________`
  - `TableName`: `______________________________`
  - `StateMachineLogGroupName`: `______________________________`
- [ ] Also run `sam validate --lint --template backend/template.yaml --region ap-south-1` if you deployed via `scripts/deploy.sh` (which runs `sam validate`).

### 3b. Smoke-Test All 4 Live API Routes + CORS Preflight

> **CORS preflight caveat:** `SeatingHttpApi` in [`backend/template.yaml`](backend/template.yaml) defines **both** `CorsConfiguration` and an explicit `OPTIONS /{proxy+}` route. Verify live HTTP API v2 preflight behavior right after deploying!

Replace `<API_URL>` (no trailing slash) and run in **Bash** (or use `curl.exe` in PowerShell):

```bash
export API_URL="<API_URL>"

# 0. CORS preflight check (verify Access-Control-Allow-Origin & 200/204 response!)
curl -i -X OPTIONS "${API_URL}/solve" \
  -H "Origin: http://localhost:5173" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: Content-Type"

# 1. Seed baseline demo (400 guests, 42 tables, H1 & H2 ON)
curl -sS -X POST "${API_URL}/events/seed-demo" \
  -H "Content-Type: application/json" \
  -d '{"scenario":"baseline"}' | head -c 400; echo

# 2. Solve baseline (expect feasible=true, version=1, hard_violations=0 across 3 flavors)
curl -sS -X POST "${API_URL}/solve" \
  -H "Content-Type: application/json" \
  -d '{"event_id":"demo-baseline"}' | python -c "import sys,json; d=json.load(sys.stdin); print('feasible:',d['feasible'],'v:',d['version'],'best:',d['best_flavor'],'elapsed:',d['elapsed_sec'],'flavors:',{k:v['hard_violations'] for k,v in d['plans'].items()})"

# 3. Repair with 5 late-RSVP guests (expect feasible=true, version=2, frozen_moved_count=0)
curl -sS -X POST "${API_URL}/repair" \
  -H "Content-Type: application/json" \
  -d '{"event_id":"demo-baseline","base_version":1,"base_flavor":"comfort","frozen_ids":["G001","G002","G004"],"new_guests":[{"id":"G401","name":"Mohit Kulkarni","family_id":"F_LATE_DEMO","age":44,"is_elder":false,"elder_priority":0,"wheelchair":false,"is_minor":false,"can_be_guardian":true,"side":"bride","diet":"veg","friend_group":null,"feud_ids":[],"is_late_rsvp":true,"frozen":false,"relation_note":"Late RSVP adult"},{"id":"G402","name":"Supriya Kulkarni","family_id":"F_LATE_DEMO","age":41,"is_elder":false,"elder_priority":0,"wheelchair":false,"is_minor":false,"can_be_guardian":true,"side":"bride","diet":"veg","friend_group":null,"feud_ids":[],"is_late_rsvp":true,"frozen":false,"relation_note":"Late RSVP adult"},{"id":"G403","name":"Pooja Kulkarni","family_id":"F_LATE_DEMO","age":74,"is_elder":true,"elder_priority":2,"wheelchair":false,"is_minor":false,"can_be_guardian":true,"side":"bride","diet":"veg","friend_group":null,"feud_ids":[],"is_late_rsvp":true,"frozen":false,"relation_note":"Late RSVP elder"},{"id":"G404","name":"Reet Kulkarni","family_id":"F_LATE_DEMO","age":11,"is_elder":false,"elder_priority":0,"wheelchair":false,"is_minor":true,"can_be_guardian":false,"side":"bride","diet":"veg","friend_group":null,"feud_ids":[],"is_late_rsvp":true,"frozen":false,"relation_note":"Late RSVP minor"},{"id":"G405","name":"Reyansh Kulkarni","family_id":"F_LATE_DEMO","age":7,"is_elder":false,"elder_priority":0,"wheelchair":false,"is_minor":true,"can_be_guardian":false,"side":"bride","diet":"veg","friend_group":null,"feud_ids":[],"is_late_rsvp":true,"frozen":false,"relation_note":"Late RSVP minor"}]}' | python -c "import sys,json; d=json.load(sys.stdin); print('feasible:',d['feasible'],'v:',d['version'],'best:',d['best_flavor'],'elapsed:',d['elapsed_sec'],'diff:',d['diff'])"

# 4. Read latest plan (and verify ?version=1)
curl -sS "${API_URL}/plan/demo-baseline" | python -c "import sys,json; d=json.load(sys.stdin); print('guests:',len(d['guests']),'latest_v:',d['latest_version'],'feasible:',d['feasible'],'best:',d['best_flavor'])"
curl -sS "${API_URL}/plan/demo-baseline?version=1" | python -c "import sys,json; d=json.load(sys.stdin); print('v:',d['version'],'guests_in_plan:',len(d['plans']['comfort']['assignment']))"

# 5. Bonus: seed & solve heater_off conflict path (expect feasible=false, hv=14, 4 fixes)
curl -sS -X POST "${API_URL}/events/seed-demo" -H "Content-Type: application/json" -d '{"scenario":"heater_off"}' > /dev/null
curl -sS -X POST "${API_URL}/solve" -H "Content-Type: application/json" -d '{"event_id":"demo-heater-off"}' | python -c "import sys,json; d=json.load(sys.stdin); c=d.get('conflict') or {}; print('feasible:',d['feasible'],'hv:',c.get('hard_violations'),'fixes:',len(c.get('fixes',[])),'summary:',c.get('summary'))"
```

- [ ] **Check:** All 4 routes return `200`, `OPTIONS` preflight succeeds cleanly with CORS headers (if `OptionsProxy` conflicts with API Gateway auto-CORS, remove `OptionsProxy` from `backend/template.yaml` and redeploy).
- [ ] **Re-seed `demo-baseline`** if desired before recording.

### 3c. Direct Step Functions Express Timing Check

Replace `<STATE_MACHINE_ARN>` and verify cold/warm `StartSyncExecution` latency (`< 20s`):

**Bash:**
```bash
time aws stepfunctions start-sync-execution \
  --region ap-south-1 \
  --state-machine-arn "<STATE_MACHINE_ARN>" \
  --name "smoke-solve-$(date +%s)" \
  --input '{"mode":"solve","event_id":"demo-baseline","solve_budget_sec":9.0}' \
  --query '{status:status,error:error,startDate:startDate,stopDate:stopDate,output:output}' \
  --output json
```

**Windows PowerShell:**
```powershell
$ts = [int][double]::Parse((Get-Date -UFormat %s))
Measure-Command {
  aws stepfunctions start-sync-execution `
    --region ap-south-1 `
    --state-machine-arn "<STATE_MACHINE_ARN>" `
    --name "smoke-solve-$ts" `
    --input '{"mode":"solve","event_id":"demo-baseline","solve_budget_sec":9.0}' `
    --query '{status:status,error:error,startDate:startDate,stopDate:stopDate,output:output}' `
    --output json | Out-Host
}
```

- [ ] Verify `status` is `"SUCCEEDED"`, `output` shows `"feasible":true`, and total elapsed wall time is `< 20s`.
- [ ] Open CloudWatch Log Group (`StateMachineLogGroupName`) and confirm Express execution log events appear (needed for the 2:20–2:50 segment of [DEMO.md](DEMO.md)).

---

## 4. Deploy Frontend via AWS Amplify Hosting

- [ ] Ensure your GitHub repo is pushed and up to date (Step 6).
- [ ] Open **AWS Console → AWS Amplify → Create new app → Deploy from GitHub**.
- [ ] Authorize GitHub OAuth, select this repository and your main branch.
- [ ] Confirm Amplify detects [`frontend/amplify.yml`](frontend/amplify.yml) (`appRoot: frontend`, `baseDirectory: dist`).
- [ ] Add **Environment variable**:
  - Key: `VITE_API_URL`
  - Value: `<ApiUrl>` from Step 3a (no trailing slash, e.g. `https://<api-id>.execute-api.ap-south-1.amazonaws.com`)
- [ ] Save and trigger **Redeploy / Build** so Vite bakes `VITE_API_URL` into the bundle.
- [ ] Copy live Amplify URL: `______________________________`
- [ ] *(Recommended)* Tighten backend CORS origin to the live Amplify URL:
  ```bash
  ALLOWED_ORIGIN="https://<your-branch>.<your-app-id>.amplifyapp.com" bash scripts/deploy.sh
  ```
- [ ] Run live browser smoke test on the Amplify URL:
  - Baseline loads cleanly (zero CORS/console errors)
  - `Solve Seating` completes `< 20s` with `0` hard violations across all 3 flavors
  - `Why here?`, `Warm-zone elder`, `Wheelchair aisle seat`, `Feuding uncle check` all work
  - `Heater Off · Infeasible` shows `14` / `0` deficit and `4` ranked fixes; `Apply Fix: Turn Heaters On` recovers
  - Freeze a card + `+ Late RSVP` (`F_LATE_DEMO`) produces `<= 12` moved and `0` frozen moved
  - `Export CSV` downloads a valid spreadsheet

---

## 5. Verify Student Status on AWS Builder Center

- [ ] Sign in to **AWS Builder Center** and confirm your **student verification** status is active/approved for **Winter Hacks: WeMakeDevs x AWS Builder Center** eligibility.

---

## 6. Confirm GitHub Repository Is Public & Secret-Free

- [ ] Inspect `git status` and recent commits — verify NO `.env`, AWS keys, `backend/samconfig.toml` with account IDs, or `backend/dist_src/` artifacts are tracked:
  ```bash
  git ls-files | grep -E '(\.env$|samconfig\.toml$|dist_src/|\.pem$|\.key$)' || echo "Clean"
  ```
  *(Also verify `.env.example` and `samconfig.toml.example` contain only placeholders.)*
- [ ] Confirm repo visibility on GitHub is set to **Public** so judges can inspect the code and [`backend/template.yaml`](backend/template.yaml).
- [ ] Push latest changes and copy public repo URL: `______________________________`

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
- [ ] Short summary highlights: 400-guest winter Indian wedding, 420 seats (40 main + 2 Reserve), physics warmth heatmap, deterministic explainable "Why here?", 3 plan flavors, repair mode with frozen cards & ripple diff, deterministic conflict explainer (`14` elders vs `0` non-draughty seats).
- [ ] Click **Submit** and save confirmation screenshot/email.

---

## 9. Post-Hackathon Teardown (After Judging Ends!)

Do **not** run teardown until judging is officially complete!

- [ ] Delete the SAM CloudFormation stack:
  ```bash
  sam delete --stack-name shaadi-seating-solver --region ap-south-1
  ```
- [ ] Delete the **AWS Amplify app** from **AWS Console → AWS Amplify**.
- [ ] Check **S3** for any leftover `aws-sam-cli-managed-default-samclisourcebucket-*` bucket objects you want cleaned up, and check **CloudWatch Logs** to confirm `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow` is removed (or expires after 7 days).
- [ ] Confirm in **Billing and Cost Management** that zero paid resources remain active.
