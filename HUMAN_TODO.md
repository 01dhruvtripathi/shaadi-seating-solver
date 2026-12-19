# Human To-Do Checklist — Final Live Release & Submission

> **BLOCKER FIRST:** Both the **AWS CLI (`aws`)** and **local AWS credentials (`~/.aws` / `AWS*`)** are missing on this machine, so all live AWS steps (`create-app`, `sam deploy`, `test-live`, live Amplify upload, live Playwright, Step Functions history capture) are **`BLOCKED`** — see [`LIVE_REPORT.md`](LIVE_REPORT.md). Every local check, test, video clip, and doc is finished.  
> **Real submission target:** **Sunday Dec 20, 2026, 10:00 PM IST** (2-hour margin before midnight).

---

## Short Ordered Checklist (with Time Estimates)

1. **[10 min] Install AWS CLI & configure `ap-south-1` credentials (+ `$5` billing alert)**
   - Restart terminal after installing so `aws` and `sam` (`1.175.0` already installed) are on `PATH`:
     ```powershell
     winget install --id Amazon.AWSCLI -e --exact
     aws configure sso --profile shaadi   # or: aws configure (default region: ap-south-1)
     aws sts get-caller-identity --region ap-south-1
     ```
   - In **AWS Console → Billing → Budgets**, create a `$0.01` zero-spend or `$5` monthly alert before deploying.

2. **[5 min] Step 1 — Create manual Amplify app FIRST (gets exact `AMPLIFY_ORIGIN` for strict CORS)**
   ```powershell
   aws amplify create-app --name shaadi-seating-solver --region ap-south-1 --query "app.{appId:appId,defaultDomain:defaultDomain}"
   # Replace <APP_ID> below:
   aws amplify create-branch --app-id <APP_ID> --branch-name main --region ap-south-1
   # Record AMPLIFY_ORIGIN = https://main.<APP_ID>.amplifyapp.com in LIVE_LOG.md
   ```
   - Apply SPA fallback rewrite (`/<*>` → `/index.html`, status `200`) and security headers from [`frontend/customHttp.yml`](frontend/customHttp.yml) in **Amplify Console → Hosting → Rewrites / Custom headers**.

3. **[10 min] Step 2 — Deploy SAM backend (`ap-south-1`, strict CORS, `EnableWarmer=true`)**
   ```bash
   AMPLIFY_ORIGIN="https://main.<APP_ID>.amplifyapp.com" bash scripts/deploy.sh
   ```
   - Record outputs (`ApiUrl`, `HealthUrl`, `StateMachineArn`, `TableName`, `DashboardName`, `WarmerScheduleName`, `StateMachineLogGroupName`) in `LIVE_LOG.md`.
   - Confirm resources belong strictly to `shaadi-seating-solver`:
     ```bash
     aws cloudformation list-stack-resources --stack-name shaadi-seating-solver --region ap-south-1 --output table
     ```

4. **[10 min] Step 3 — Verify live backend, Step Functions run & EventBridge warmer (`≤ 30–40` reqs)**
   ```bash
   make test-live API_URL="<ApiUrl>" ORIGIN="https://main.<APP_ID>.amplifyapp.com" SFN_ARN="<StateMachineArn>"
   # Save execution history for the video:
   aws stepfunctions describe-execution --execution-arn "<EXEC_ARN>" --region ap-south-1 > docs/step-functions-run.txt
   aws stepfunctions get-execution-history --execution-arn "<EXEC_ARN>" --region ap-south-1 >> docs/step-functions-run.txt
   ```
   - Wait **10 minutes**, then check CloudWatch **Lambda → `ApiFunction` Invocations** (or `shaadi-seating-solver-dashboard` + 3 alarms) to confirm EventBridge Scheduler (`rate(5 minutes)`) pinged `GET /health`.

5. **[10 min] Step 4–5 — Build & manually upload frontend zip to Amplify + live check**
   ```powershell
   $env:VITE_API_URL="<ApiUrl>"   # no trailing slash
   cd frontend; npm run build; Compress-Archive -Path dist\* -DestinationPath ..\frontend-dist.zip -Force; cd ..
   aws amplify create-deployment --app-id <APP_ID> --branch-name main --region ap-south-1
   # PUT frontend-dist.zip to zipUploadUrl (curl -T frontend-dist.zip "<zipUploadUrl>")
   aws amplify start-deployment --app-id <APP_ID> --branch-name main --job-id <JOB_ID> --region ap-south-1
   aws amplify get-job --app-id <APP_ID> --branch-name main --job-id <JOB_ID> --region ap-south-1
   ```
   - Open `https://main.<APP_ID>.amplifyapp.com` and `.../#judge`: verify `API online`, **no** `"Offline sample, not live"` banner, run all 6 proofs, check mobile `375px`, and re-record live clips (`BASE_URL=<AMPLIFY_URL> API_URL=<ApiUrl> node frontend/scripts/record_demo.mjs`). *(Remember: delete `frontend-dist.zip` — never commit it!)*

6. **[10 min] Push to GitHub & make repo Public**
   - No git remote is configured yet (`git remote -v` is empty):
     ```bash
     git remote add origin https://github.com/<YOU>/shaadi-seating-solver.git
     git push -u origin master --tags
     ```
   - Switch repository visibility to **Public**, paste topics from [`github-topics.txt`](github-topics.txt), and verify zero secrets/env files appear on GitHub.

7. **[15 min] AWS Builder Center Student Verification (MANDATORY for prize)**
   - Log in to **AWS Builder Center**, complete **student verification**, add a clear **profile picture and bio**, and confirm your student badge is active.

8. **[10 min] Record the 20-second AWS Step Functions console clip**
   - Follow **Part 1** of [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md) (`ap-south-1` → Step Functions → `SeatingStateMachine` graph + CloudWatch dashboard) and save as `video/sfn_console_20s.mp4`.

9. **[20 min] Record voiceover, assemble `< 3:00` video & upload**
   - Follow **Part 2** (Clipchamp) or **Part 3** (OBS) of [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md) using `video/master_silent.mp4` (`2:04.64`) + `sfn_console_20s.mp4` + [`VOICEOVER.md`](VOICEOVER.md) (`247` words) + `assets/video/captions.srt`.
   - Upload **Unlisted or Public** to YouTube/Loom with thumbnail `assets/cover-1280x720.png`. **Test the link in an incognito browser window!**

10. **[10 min] Fill submission form & verify (before Sun Dec 20, 10:00 PM IST)**
    - Paste every field from [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md) (update live URL, video URL, and GitHub URL slots in `README.md` too; invite any teammates *before* submit — team locks on submit!).
    - Submit, then **reopen the submission page** to confirm video link, live URL, repo link, and writeup all display cleanly. Save a confirmation screenshot.

11. **[5 min, AFTER judging ends] Tear down AWS resources**
    ```bash
    bash scripts/teardown.sh
    ```
    *(Reads stack `shaadi-seating-solver` and Amplify App ID from `LIVE_LOG.md`, prompts for `DELETE`, never runs automatically.)*
