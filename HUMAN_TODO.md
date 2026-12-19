# Human To-Do Checklist — Final Submission & Post-Judging Teardown

> **Live AWS Status:** Backend (`ap-south-1`), Amplify Hosting (**`https://main.d2q3i7xzaymsbe.amplifyapp.com`**), EventBridge 5-min warmer, CloudWatch alarms (`3/3 OK`), `docs/step-functions-run.txt`, live Playwright E2E (`11/11`, `22/22` axe), and live `video/master_silent.mp4` (`2:05.36`) are **DONE** — see [`LIVE_REPORT.md`](LIVE_REPORT.md) and [`LIVE_LOG.md`](LIVE_LOG.md).  
> **Real submission target:** **Sunday Dec 20, 2026, 10:00 PM IST** (2-hour margin before midnight).

---

## Completed Automated / AWS Steps

- [x] **AWS CLI & auth (`ap-south-1`):** `aws-cli/2.44.5`, `aws login` (`default`), account `****3818` (`AccountFullAccessRole`).
- [x] **Step 1 — Amplify app created:** `shaadi-seating-solver`, App ID `d2q3i7xzaymsbe`, branch `main`, URL `https://main.d2q3i7xzaymsbe.amplifyapp.com`, SPA regex rewrite + 5 custom security headers verified live.
- [x] **Step 2 — SAM backend deployed (`ap-south-1`):** Stack `shaadi-seating-solver` (`CREATE_COMPLETE`, `30` resources, `SolveReservedConcurrency=0` for new-account Lambda quota `10`), `ApiUrl` `https://m6olxubk19.execute-api.ap-south-1.amazonaws.com`, strict CORS locked to Amplify origin.
- [x] **Step 3 — Live smoke test, SFN evidence & EventBridge warmer:** `scripts/test_live.py` **`13/13` passed** (`13/30` reqs); `docs/step-functions-run.txt` (**5/5** Express executions succeeded, `0` unredacted 12-digit IDs); EventBridge warmer verified (`3` fires, `0` errors); CloudWatch alarms `3/3 OK`.
- [x] **Step 4–5 — Frontend Amplify deploy & live E2E/axe:** Job `2` `SUCCEED` (`frontend-dist.zip` deleted); live Playwright **`11/11`**, axe **`22/22`** (`0` critical/serious/moderate), mobile `375/375`.
- [x] **Step 6 — Live silent video & synced script/captions:** `8` live `1920×1080` `.webm` clips, `video/master_silent.mp4` (`125.36s`, `7,631,623 B`, `0` audio streams), `VOICEOVER.md` (`242` words, `115.8 wpm`), `assets/video/captions.srt` (`8` cues, `1,914 B`), refreshed `desktop.png`, `cover-1280x720.png`, `mobile.png`.

---

## Remaining Human-Only Steps

1. **[2 min] Confirm AWS billing budget alert (if not already set)**
   - In **AWS Console → Billing → Budgets**, make sure a `$0.01` zero-spend or `$5` monthly cost alert with confirmed email is active.

2. **[5 min] Push to GitHub & make repo Public (`https://github.com/01dhruvtripathi/shaadi-seating-solver`)**
   - Repo is currently Private and ready for push + Public visibility (after verification):
     ```bash
     git remote add origin https://github.com/01dhruvtripathi/shaadi-seating-solver.git
     git push -u origin master --tags
     ```
   - Switch visibility to **Public**, paste topics from [`github-topics.txt`](github-topics.txt), and verify zero secrets/env files appear on GitHub. *(Note: `docs/step-functions-run.txt` is intentionally gitignored as a local redacted log.)*

3. **[15 min] AWS Builder Center Student Verification (MANDATORY for prize)**
   - Log in to **AWS Builder Center**, complete **student verification**, add a clear **profile picture and bio**, and confirm your student badge is active.

4. **[10 min] Record the 20-second AWS Step Functions console clip**
   - Follow **Part 1** of [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md) (`ap-south-1` → Step Functions → `SeatingStateMachine-JuGQzEo8Ldy6` graph + CloudWatch dashboard `shaadi-seating-solver-dashboard`, plus `docs/step-functions-run.txt`) and save as `video/sfn_console_20s.mp4`.

5. **[20 min] Record voiceover, assemble `< 3:00` video & upload**
   - Follow **Part 2** (Clipchamp) or **Part 3** (OBS) of [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md) using `video/master_silent.mp4` (`2:05.36`) + `video/sfn_console_20s.mp4` + [`VOICEOVER.md`](VOICEOVER.md) (`242` words) + [`assets/video/captions.srt`](assets/video/captions.srt).
   - Upload **Unlisted or Public** to YouTube/Loom with thumbnail [`assets/cover-1280x720.png`](assets/cover-1280x720.png). **Test the link in an incognito browser window!**

6. **[10 min] Fill submission form & verify (before Sun Dec 20, 2026, 10:00 PM IST)**
   - Paste every field from [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md) (live URL and GitHub URL are already filled; add your uploaded video URL in `README.md` too; invite any teammates *before* submit — team locks on submit!).
   - Submit, then **reopen the submission page** to confirm video link, live URL, repo link, and writeup all display cleanly. Save a confirmation screenshot.

7. **[5 min, ONLY AFTER judging ends] Tear down AWS resources**
   ```bash
   bash scripts/teardown.sh
   ```
   - Reads stack `shaadi-seating-solver` and Amplify App ID `d2q3i7xzaymsbe` from `LIVE_LOG.md` and prompts for `DELETE` (never runs automatically).
   - Also empty and delete the SAM managed artifact S3 bucket **`aws-sam-cli-managed-default-samclisourcebucket-zu64l4zwwndo`** in `ap-south-1` if no longer needed, and verify zero active resources in Billing Console.
