# Submission Checklist — Winter Hacks: WeMakeDevs × AWS Builder Center

> **Hard personal buffer:** Submit **before Sunday Dec 20, 2026, 10:00 PM IST (22:00 IST)** to leave clean margin before midnight.

---

## 1. Winter Hacks Form Fields (Exact Paste / Attach)

| Form Field | Exact Value / File to Paste or Attach |
| --- | --- |
| **Project Name** | `Shaadi Seating Solver` |
| **Tagline / One-Liner** | `Deterministic winter-wedding seating optimizer for 400 guests on serverless AWS — elders warm, wheelchairs accessible, feuding uncles apart, late RSVPs repaired around printed cards.` |
| **Short Summary (`< 120` words)** | Paste the **Short Bullet Version** from [`WRITEUP.md`](WRITEUP.md) |
| **Full Project Description (`< 600` words)** | Paste the **Main Writeup** from [`WRITEUP.md`](WRITEUP.md) |
| **Live Demo URL** | `<AMPLIFY_URL_AFTER_DEPLOY>` *(slot — fill after manual Amplify zip deploy, e.g. `https://main.<app-id>.amplifyapp.com`)* |
| **Judge Fast-Path URL** | `<AMPLIFY_URL_AFTER_DEPLOY>#judge` |
| **Demo Video URL (`≤ 3:00`)** | `<DEMO_VIDEO_URL_AFTER_RECORDING>` *(slot — Public/Unlisted, tested in incognito; follow [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md) + [`VOICEOVER.md`](VOICEOVER.md))* |
| **GitHub Repository URL** | `<PUBLIC_GITHUB_REPO_URL>` *(slot — no git remote configured yet; push `master` + tags and make Public)* |
| **GitHub Topics** | Paste all 16 lines from [`github-topics.txt`](github-topics.txt) |
| **License** | `MIT` ([`LICENSE`](LICENSE)) |
| **AWS Region** | `ap-south-1` (Mumbai) |
| **AWS Services Used** | `AWS Amplify Hosting, Amazon API Gateway (HTTP API v2), AWS Lambda (Python 3.12, pure stdlib), AWS Step Functions (Express), Amazon DynamoDB (On-Demand single-table), Amazon EventBridge Scheduler (rate(5 minutes) warmer), Amazon CloudWatch (Dashboard, Alarms, 7-day Logs), AWS SAM` |
| **Architecture Diagram** | Attach [`assets/architecture.svg`](assets/architecture.svg) (`1200×640`, valid XML) |
| **Supporting Docs in Repo** | [`JUDGES.md`](JUDGES.md), [`BENCHMARK.md`](BENCHMARK.md), [`IMPACT.md`](IMPACT.md), [`WRITEUP.md`](WRITEUP.md), [`VOICEOVER.md`](VOICEOVER.md), [`SHOTLIST.md`](SHOTLIST.md), [`FINAL_REPORT.md`](FINAL_REPORT.md) |

---

## 2. Human-Only Steps (Cannot Be Automated Locally)

- [ ] **AWS Builder Center student check:** Log in to AWS Builder Center and verify your **student status badge** is active for Winter Hacks eligibility.
- [ ] **AWS CLI credentials (`ap-south-1`):** Run `aws configure sso --profile shaadi` (or `aws configure` with least-privilege IAM — never root, never commit keys) and verify `aws sts get-caller-identity --region ap-south-1`.
- [ ] **Billing alert BEFORE deploy:** AWS Console → Billing → Budgets → create a `$0.01` zero-spend or `$5` monthly cost alert with confirmed email.
- [ ] **Deploy SAM backend (`ap-south-1`):** Run `bash scripts/deploy.sh` (deploys 6 HTTP routes, `ThrottlingRateLimit: 10`, `ThrottlingBurstLimit: 20`, `SolveReservedConcurrency: 5`, `EnableWarmer: true`, DynamoDB `PAY_PER_REQUEST`, Step Functions Express, Dashboard + 3 Alarms). Save outputs:
  - `ApiUrl`: `______________________________`
  - `HealthUrl`: `______________________________`
  - `StateMachineArn`: `______________________________`
  - `TableName`: `______________________________`
  - `DashboardName`: `______________________________`
  - `WarmerScheduleName`: `______________________________`
  - `StateMachineLogGroupName`: `______________________________`
- [ ] **Make GitHub repo Public & verify clean:** Push final `master` (merge from `win`, tag `v4-win`), add topics from [`github-topics.txt`](github-topics.txt), and verify no `.env`, `samconfig.toml`, `dist_src/`, or keys are tracked.
- [ ] **Deploy frontend on AWS Amplify Hosting:** Create app from public GitHub repo (`master`), verify `frontend/amplify.yml` (`appRoot: frontend`, `baseDirectory: dist`), set **`VITE_API_URL=<ApiUrl>`** (no trailing slash), deploy, and copy `<LIVE_AMPLIFY_URL>`.
- [ ] **Lock strict backend CORS to Amplify origin (REQUIRED):**
  ```bash
  AMPLIFY_ORIGIN="<LIVE_AMPLIFY_URL>" bash scripts/deploy.sh
  ```
- [ ] **Run live smoke test (`≤ 30` reqs):**
  ```bash
  make test-live API_URL="<ApiUrl>" ORIGIN="<LIVE_AMPLIFY_URL>" SFN_ARN="<StateMachineArn>"
  ```
  Also open `<LIVE_AMPLIFY_URL>#judge`, run all 6 proofs, verify `API online · Xms` header badge, `How this runs on AWS` stage timings + ARN link, `POST /events` share link reload (`?event=shaadi-...`), and confirm EventBridge warmer pings appear in CloudWatch.
- [ ] **Record & upload demo video (`2:50`, `≤ 3:00`):** Follow [`VOICEOVER.md`](VOICEOVER.md) + [`SHOTLIST.md`](SHOTLIST.md) at 1920×1080; verify `<YOUTUBE_OR_LOOM_URL>` opens cleanly in an **incognito** window.
- [ ] **Submit Winter Hacks form before Sun Dec 20, 2026, 10:00 PM IST:** Fill every field in Section 1, replace all 3 placeholders (`<LIVE_AMPLIFY_URL>`, `<YOUTUBE_OR_LOOM_URL>`, `<PUBLIC_GITHUB_REPO_URL>`), attach `assets/architecture.svg`, click **Submit**, and save confirmation screenshot.
- [ ] **Post-judging teardown (ONLY after judging ends!):** Run `bash scripts/teardown.sh` (reads stack name + Amplify App ID from `LIVE_LOG.md`, prompts for `DELETE`), or run `sam delete --stack-name shaadi-seating-solver --region ap-south-1` and delete the Amplify app in AWS Console. Confirm zero active billable resources in Billing Console.

---

## 3. Verified Pre-Submission Facts (Quick Check)

- `backend/template.yaml`: `ThrottlingRateLimit: 10`, `ThrottlingBurstLimit: 20`, `SolveReservedConcurrency: 5`, `EnableWarmer: "true"`, strict `AllowedOrigins` (`CommaDelimitedList`, never `*`), 6 HTTP API routes.
- `frontend/src/data/offline_sample.json`: `143,554` bytes (`140.19 KiB`), real solver output (`hv=0` baseline ×3, `mv=4, frz=0` at warm `T28`, `heater_off` `14` vs `0` + 4 fixes, `naive` `16` hard violations).
- `assets/architecture.svg`: `17,900` bytes, valid XML (`1200×640`).
- `.env.example`: zero secrets (`VITE_API_URL=http://127.0.0.1:8787` + commented placeholder).
- `LICENSE`: MIT License.
- `W9` (Amazon Bedrock NL rules): honestly skipped (no local AWS account/model access).
