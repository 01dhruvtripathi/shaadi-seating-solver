# Human To-Do Checklist — Final Submission & Post-Judging Teardown

> **Live AWS & Repo Status:** Backend (`ap-south-1`), Amplify Hosting (**`https://main.d2q3i7xzaymsbe.amplifyapp.com`**), EventBridge 5-min warmer, CloudWatch alarms (`3/3 OK`), `docs/step-functions-run.txt`, live Playwright E2E (`11/11`, `22/22` axe), Public GitHub repo (`https://github.com/01dhruvtripathi/shaadi-seating-solver`, `90b5db1`, all 7 tags, 16 topics), and upload-ready narrated video [`video/final_submission.mp4`](video/final_submission.mp4) (`2:37.20`) are **DONE** — see [`LIVE_REPORT.md`](LIVE_REPORT.md) and [`LIVE_LOG.md`](LIVE_LOG.md).  
> **Real submission target:** **Sunday Dec 20, 2026, 10:00 PM IST** (2-hour margin before midnight).

---

## Completed Automated / AWS / Repo / Video Steps

- [x] **AWS CLI & auth (`ap-south-1`):** `aws-cli/2.44.5`, `aws login` (`default`), account `****3818` (`AccountFullAccessRole`).
- [x] **Step 1 — Amplify app created:** `shaadi-seating-solver`, App ID `d2q3i7xzaymsbe`, branch `main`, URL `https://main.d2q3i7xzaymsbe.amplifyapp.com`, SPA regex rewrite + 5 custom security headers verified live.
- [x] **Step 2 — SAM backend deployed (`ap-south-1`):** Stack `shaadi-seating-solver` (`CREATE_COMPLETE`, `30` resources, `SolveReservedConcurrency=0` for new-account Lambda quota `10`), `ApiUrl` `https://m6olxubk19.execute-api.ap-south-1.amazonaws.com`, strict CORS locked to Amplify origin.
- [x] **Step 3 — Live smoke test, SFN evidence & EventBridge warmer:** `scripts/test_live.py` **`13/13` passed** (`13/30` reqs); `docs/step-functions-run.txt` (**5/5** Express executions succeeded, `0` unredacted 12-digit IDs, gitignored locally); EventBridge warmer verified (`3` fires, `0` errors); CloudWatch alarms `3/3 OK`.
- [x] **Step 4–5 — Frontend Amplify deploy & live E2E/axe:** Job `2` `SUCCEED` (`frontend-dist.zip` deleted); live Playwright **`11/11`**, axe **`22/22`** (`0` critical/serious/moderate), mobile `375/375`.
- [x] **GitHub push & Public visibility:** Pushed `master` (`90b5db1`) + all 7 tags to `https://github.com/01dhruvtripathi/shaadi-seating-solver`, switched to **Public**, set homepage and all 16 topics from [`github-topics.txt`](github-topics.txt) (unauthenticated HTTP 200 verified on repo page and raw `README.md`).
- [x] **Live silent master & upload-ready narrated video (`< 3:00`):**
  - [`video/master_silent.mp4`](video/master_silent.mp4) (`125.36s`, `7,631,623 B`, `0` audio streams, untouched) + [`VOICEOVER.md`](VOICEOVER.md) (`242` words) + [`assets/video/captions.srt`](assets/video/captions.srt) (`8` cues).
  - [`video/sfn_workflow_20s.mp4`](video/sfn_workflow_20s.mp4) (`20.00s`, `1,147,328 B`, `0` audio streams) — **real CloudWatch Logs execution-trace replay** from `seating_workflow.asl.json` + redacted `docs/step-functions-run.txt` *(not an AWS Console screen recording; zero fake Console chrome)*.
  - [`video/final_submission.mp4`](video/final_submission.mp4) (**`157.20s` / `2:37.20`**, `16,927,140 B`, `861.4 kbps`, `1920×1080`, `25 fps`, H.264 `yuv420p`, `AAC 48 kHz stereo`, **`-16.0 LUFS` / `-2.2 dBFS` peak**, embedded `mov_text` English subs) + [`video/final_submission_captions.srt`](video/final_submission_captions.srt) (`30` cues, `3,102 B`). **Disclosure:** narrated via **`edge-tts 7.4.2` neural TTS (`en-IN-NeerjaExpressiveNeural`)**; optionally swap in your own recorded voice or AWS Console clip before uploading!

---

## Remaining Human-Only Steps

1. **[2 min] Confirm AWS billing budget alert (if not already set)**
   - In **AWS Console → Billing → Budgets**, make sure a `$0.01` zero-spend or `$5` monthly cost alert with confirmed email is active.

2. **[15 min] AWS Builder Center Student Verification (MANDATORY for prize)**
   - Log in to **AWS Builder Center**, complete **student verification**, add a clear **profile picture and bio**, and confirm your student badge is active.

3. **[5 min] Upload [`video/final_submission.mp4`](video/final_submission.mp4) (`2:37.20`) & test incognito**
   - *(Optional)* Swap in your own recorded voiceover (`VOICEOVER.md`) and/or a manual 20s AWS Console recording per [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md) if you prefer not to use neural TTS (`en-IN-NeerjaExpressiveNeural`) + CloudWatch Logs trace replay.
   - Upload **Unlisted or Public** to YouTube/Loom with thumbnail [`assets/cover-1280x720.png`](assets/cover-1280x720.png) and captions [`video/final_submission_captions.srt`](video/final_submission_captions.srt). **Test `<DEMO_VIDEO_URL_AFTER_RECORDING>` in an incognito browser window!**

4. **[10 min] Fill submission form & verify (before Sun Dec 20, 2026, 10:00 PM IST)**
   - Paste every field from [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md) (live URL and Public GitHub URL are ready; replace `<DEMO_VIDEO_URL_AFTER_RECORDING>` in `README.md` too; invite any teammates *before* submit — team locks on submit!).
   - Submit, then **reopen the submission page** to confirm video link, live URL, repo link, and writeup all display cleanly. Save a confirmation screenshot.

5. **[5 min, ONLY AFTER judging ends] Tear down AWS resources**
   ```bash
   bash scripts/teardown.sh
   ```
   - Reads stack `shaadi-seating-solver` and Amplify App ID `d2q3i7xzaymsbe` from `LIVE_LOG.md` and prompts for `DELETE` (never runs automatically).
   - Also empty and delete the SAM managed artifact S3 bucket **`aws-sam-cli-managed-default-samclisourcebucket-zu64l4zwwndo`** in `ap-south-1` if no longer needed, and verify zero active resources in Billing Console.
