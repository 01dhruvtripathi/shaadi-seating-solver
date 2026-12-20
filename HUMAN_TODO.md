# Human To-Do Checklist — Final Submission & Post-Judging Teardown

> **Live AWS, Repo & Video v2 Status:** Backend (`ap-south-1`, `UPDATE_COMPLETE`, `30` resources, `7`-day retention on SFN + all 6 Lambda log groups), Amplify Hosting (**`https://main.d2q3i7xzaymsbe.amplifyapp.com`**, Job `3`, `21/21` SHA256 match), Public GitHub repo (`https://github.com/01dhruvtripathi/shaadi-seating-solver`, HTTP `200`, tags through **`v6-video-docs`**), and frame-locked upload-ready video [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) (**`2:53.90`**, `30/30` cues locked `+0.05..+0.15s`, ARN `<REDACTED>`) are **DONE** — see [`LIVE_REPORT.md`](LIVE_REPORT.md), [`BUGHUNT_REPORT.md`](BUGHUNT_REPORT.md), and [`VIDEO_REPORT.md`](VIDEO_REPORT.md).  
> **Real submission deadline:** **Sunday Dec 20, 2026, midnight IST** (personal target **6:00 PM IST**; safe buffer **10:00 PM IST**).

---

## Completed Automated / AWS / Repo / Video Steps

- [x] **AWS CLI & auth (`ap-south-1`):** `aws-cli/2.44.5`, `aws login` (`default`), account `****3818` (`AccountFullAccessRole`).
- [x] **Amplify Hosting deployed:** `shaadi-seating-solver`, App ID `d2q3i7xzaymsbe`, branch `main`, Job **`3`** `SUCCEED` (`21/21` live SHA256 match, SPA rewrite + 5 security headers live).
- [x] **SAM backend deployed (`ap-south-1`):** Stack `shaadi-seating-solver` (`UPDATE_COMPLETE`, `30` resources, `SolveReservedConcurrency=0` for new-account Lambda quota `10`), `ApiUrl` `https://m6olxubk19.execute-api.ap-south-1.amazonaws.com`, `/health` `version: "v5-final"`, strict CORS locked to Amplify + local dev origins (`X-Request-Id` allowed/exposed).
- [x] **Live checks, perf, bug hunt & log retention:** `scripts/test_live.py` `13/13`, `PERF_LOG.md` (cold `6.35s`, warm `2.39–3.59s`, 5-seed `2.91s`), `BUGHUNT_REPORT.md` (`0` P0, `0` open P1, `15/15` oracle `0` mismatches, Lighthouse Desktop `100/100/100/100` / Mobile `83/100/100/100`, `31/31` live axe `0/0/0`), EventBridge warmer `12/hr` baseline (`0` errors), CloudWatch alarms `3/3 OK`, **`7`-day retention set on SFN + all 6 Lambda log groups**.
- [x] **GitHub push & Public visibility:** `master` == `origin/master` pushed with all tags (`v1-baseline` .. `v6-video-docs`), **Public** (HTTP `200` unauthenticated), homepage + all 16 topics from [`github-topics.txt`](github-topics.txt), secret scan clean.
- [x] **Frame-locked v2 video (`< 3:00`):**
  - [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) (**`173.90s` / `2:53.90`**, `16.60 MiB`, `1920×1080`, `30 fps`, `h264 bt709`, `AAC 48 kHz stereo`, **`-16.00 LUFS` / `-3.91 dBTP`**, `A/V diff 0.012s`, `0` flashes/spinners, ARN `<REDACTED>` across `402/670` frames) + [`video/v2/final_submission_v2.srt`](video/v2/final_submission_v2.srt) (`39` cues, `<= 41` chars/line, `<= 16.49` CPS). **Disclosure:** `en-IN-PrabhatNeural` (`edge-tts 7.4.2`, `+8%`) + CloudWatch Logs replay `video/sfn_workflow_20s.mp4`.
  - Own-voice kit ready in `video/v2/own_voice/` (`silent_master_v2.mp4`, `script.md`, `mux_own_voice.py`). Legacy v1 fallback preserved at `video/final_submission.mp4` (`2:37.20`).

- [x] **AWS Builder Center student verification, profile picture & bio:** Confirmed done by user (`2026-12-20 13:55 IST`).
- [x] **GitHub Release published:** https://github.com/01dhruvtripathi/shaadi-seating-solver/releases/tag/v7-submission-ready (`4/4` assets uploaded: `final_submission_v2.mp4`, `final_submission_v2.srt`, `architecture.svg`, `cover-1280x720.png`).

- [x] **AWS Billing Budget Alert:** `My Monthly Cost Budget` (`$11.00` monthly, current spend `$0.00`, `OK`) verified live (`2026-12-20 14:05 IST`). *(Check your inbox and click the AWS email-verification link if added after Sep 30, 2026 so alert emails deliver!)*

---

## Remaining Human-Only Steps

1. **[8 min] Watch [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) (`2:53.90`), upload & test incognito**
   - *(Optional)* Record your own voiceover with `video/v2/own_voice/silent_master_v2.mp4` + `script.md` + `mux_own_voice.py` (or a manual 20s AWS Console clip per [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md)).
   - Upload **Unlisted or Public** to YouTube/Loom with thumbnail [`assets/cover-1280x720.png`](assets/cover-1280x720.png) and sidecar captions [`video/v2/final_submission_v2.srt`](video/v2/final_submission_v2.srt).
   - **Test `<DEMO_VIDEO_URL_AFTER_RECORDING>` in an incognito browser window** to confirm playback with sound and no login wall!

2. **[10 min] Fill submission form & verify (target 6:00 PM IST; deadline midnight IST)**
   - Paste every field from [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md), confirm solo/team (team locks on submit!), replace `<DEMO_VIDEO_URL_AFTER_RECORDING>` in `README.md` & `SUBMISSION_CHECKLIST.md` if desired, click **Submit**, then **reopen the submission page** to verify every link renders cleanly. Save a confirmation screenshot.

3. **[5 min, ONLY AFTER judging ends] Tear down AWS resources**
   ```bash
   bash scripts/teardown.sh
   ```
   - Reads stack `shaadi-seating-solver` and Amplify App ID `d2q3i7xzaymsbe` from `LIVE_LOG.md` and prompts for `DELETE` (never runs automatically).
   - Also empty and delete the SAM managed artifact S3 bucket **`aws-sam-cli-managed-default-samclisourcebucket-zu64l4zwwndo`** in `ap-south-1` if no longer needed, and verify zero active resources in Billing Console.
