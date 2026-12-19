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
| **Live Demo URL** | `https://main.d2q3i7xzaymsbe.amplifyapp.com` |
| **Judge Fast-Path URL** | `https://main.d2q3i7xzaymsbe.amplifyapp.com#judge` |
| **Demo Video URL (`≤ 3:00`)** | `<DEMO_VIDEO_URL_AFTER_RECORDING>` *(slot — record voiceover over `video/master_silent.mp4` (`2:05.36`) + 20s SFN console clip per [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md), upload Public/Unlisted, test in incognito)* |
| **GitHub Repository URL** | `https://github.com/01dhruvtripathi/shaadi-seating-solver` *(currently Private — push `master --tags`, set Public, and apply topics from [`github-topics.txt`](github-topics.txt) after verification)* |
| **GitHub Topics** | Paste all 16 lines from [`github-topics.txt`](github-topics.txt) |
| **License** | `MIT` ([`LICENSE`](LICENSE)) |
| **AWS Region** | `ap-south-1` (Mumbai) |
| **AWS Services Used** | `AWS Amplify Hosting, Amazon API Gateway (HTTP API v2), AWS Lambda (Python 3.12, pure stdlib), AWS Step Functions (Express), Amazon DynamoDB (On-Demand single-table), Amazon EventBridge Scheduler (rate(5 minutes) warmer), Amazon CloudWatch (Dashboard, Alarms, 7-day Logs), AWS SAM` |
| **Architecture Diagram** | Attach [`assets/architecture.svg`](assets/architecture.svg) (`1200×640`, valid XML) |
| **Supporting Docs in Repo** | [`JUDGES.md`](JUDGES.md), [`BENCHMARK.md`](BENCHMARK.md), [`IMPACT.md`](IMPACT.md), [`WRITEUP.md`](WRITEUP.md), [`VOICEOVER.md`](VOICEOVER.md), [`SHOTLIST.md`](SHOTLIST.md), [`FINAL_REPORT.md`](FINAL_REPORT.md), [`LIVE_REPORT.md`](LIVE_REPORT.md) *(plus [`docs/step-functions-run.txt`](docs/step-functions-run.txt), local redacted log, gitignored)* |

---

## 2. Deployment & Human Steps Checklist

- [x] **AWS CLI credentials (`ap-south-1`):** Verified `aws-cli/2.44.5` via `aws login` (`default`, masked account `****3818`, `AccountFullAccessRole`, `ap-south-1`).
- [ ] **Billing alert check:** Confirm AWS Console → Billing → Budgets has a `$0.01` zero-spend or `$5` monthly cost alert with confirmed email.
- [x] **Deploy SAM backend (`ap-south-1`):** Stack `shaadi-seating-solver` `CREATE_COMPLETE` (`30` resources; `SolveReservedConcurrency=0` due to new-account Lambda quota `10`, `EnableWarmer: true`, `ThrottlingRateLimit: 10`, `ThrottlingBurstLimit: 20`). Recorded outputs (account ID redacted):
  - `ApiUrl`: `https://m6olxubk19.execute-api.ap-south-1.amazonaws.com`
  - `HealthUrl`: `https://m6olxubk19.execute-api.ap-south-1.amazonaws.com/health`
  - `StateMachineArn`: `arn:aws:states:ap-south-1:<ACCOUNT_ID>:stateMachine:SeatingStateMachine-JuGQzEo8Ldy6`
  - `TableName`: `shaadi-seating-solver-SeatingTable-TKTXNDJBYEDK`
  - `DashboardName`: `shaadi-seating-solver-dashboard`
  - `WarmerScheduleName`: `shaadi-seating-solver-api-warmer`
  - `StateMachineLogGroupName`: `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow`
  - SAM managed S3 bucket (teardown note): `aws-sam-cli-managed-default-samclisourcebucket-zu64l4zwwndo`
- [x] **Deploy frontend on AWS Amplify Hosting & lock strict CORS:** App ID `d2q3i7xzaymsbe`, branch `main`, Job `2` `SUCCEED` (`https://main.d2q3i7xzaymsbe.amplifyapp.com`), SPA regex rewrite + 5 security headers live, API Gateway `AllowOrigins` locked strictly to Amplify + local dev origins (zero `*`).
- [x] **Run live smoke test, SFN evidence, EventBridge warmer & live Playwright/axe:**
  - `scripts/test_live.py`: **`13/13` passed** (`13/30` reqs, cold `6.27s`, warm `2.36s`).
  - [`docs/step-functions-run.txt`](docs/step-functions-run.txt) *(local redacted log, gitignored)*: **5/5** Express executions `SUCCEEDED` (`216,032 B`, `0` unredacted 12-digit IDs).
  - EventBridge warmer (`≥ 10 min` check): **3** fires, `0` errors; idle `ApiFunction` `2.42 ms`. CloudWatch alarms **3/3 `OK`**.
  - Live Playwright E2E + axe: **`11/11`**, **`22/22`** axe (`0` crit/ser/mod), mobile `375/375`, `#judge` `6/6 passed`, `API online`.
- [x] **Live silent video & captions:** `video/master_silent.mp4` (`125.36s`, `7,631,623 B`, `1920×1080`, `25 fps`, `0` audio streams), [`VOICEOVER.md`](VOICEOVER.md) (`242` words, `115.8 wpm`), [`assets/video/captions.srt`](assets/video/captions.srt) (`8` cues, `1,914 B`).
- [ ] **AWS Builder Center student check:** Log in to AWS Builder Center, add profile pic + bio, and verify your **student status badge** is active for Winter Hacks eligibility.
- [ ] **Make GitHub repo Public & verify clean:** Push `master --tags` to `https://github.com/01dhruvtripathi/shaadi-seating-solver`, switch visibility from Private to **Public**, add topics from [`github-topics.txt`](github-topics.txt), and verify no `.env`, `samconfig.toml`, `dist_src/`, or keys are tracked.
- [ ] **Record 20s SFN console clip, record voiceover & upload (`~2:25`, `≤ 3:00`):** Follow [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md) + [`VOICEOVER.md`](VOICEOVER.md); test `<DEMO_VIDEO_URL_AFTER_RECORDING>` in an **incognito** window.
- [ ] **Submit Winter Hacks form before Sun Dec 20, 2026, 10:00 PM IST:** Fill Section 1, replace `<DEMO_VIDEO_URL_AFTER_RECORDING>` (and verify GitHub repo is Public), attach `assets/architecture.svg`, click **Submit**, and save confirmation screenshot.
- [ ] **Post-judging teardown (ONLY after judging ends!):** Run `bash scripts/teardown.sh` (deletes stack `shaadi-seating-solver` + Amplify App `d2q3i7xzaymsbe` after `DELETE` prompt), empty/delete SAM bucket `aws-sam-cli-managed-default-samclisourcebucket-zu64l4zwwndo` if desired, and confirm zero active billable resources in Billing Console.

---

## 3. Verified Pre-Submission Facts (Quick Check)

- `backend/template.yaml`: `ThrottlingRateLimit: 10`, `ThrottlingBurstLimit: 20`, `SolveReservedConcurrency` (`Default: 5`, `MinValue: 0`, deployed live at `0` for new-account quota `10`), `EnableWarmer: "true"`, strict `AllowedOrigins` (`CommaDelimitedList`, never `*`), 6 HTTP API routes.
- `frontend/src/data/offline_sample.json`: `143,554` bytes (`140.19 KiB`), real solver output (`hv=0` baseline ×3, `mv=4, frz=0` at warm `T28`, `heater_off` `14` vs `0` + 4 fixes, `naive` `16` hard violations).
- `assets/architecture.svg`: `17,900` bytes, valid XML (`1200×640`).
- `.env.example`: zero secrets (`VITE_API_URL=http://127.0.0.1:8787` + commented placeholder).
- `LICENSE`: MIT License.
- `W9` (Amazon Bedrock NL rules): honestly skipped (not implemented / no Bedrock model access configured).
