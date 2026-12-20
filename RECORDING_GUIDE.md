# Recording Guide — Upload-Ready Video, Disclosures & Optional Human Voiceover

An upload-ready, frame-locked **`2:53.90` (`173.90s`, strictly `< 3:00`)** video is already built at [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4). This guide documents exactly how it was produced (**full disclosure**) and how to **optionally** swap in your own recorded voice or a live AWS Console capture before uploading.

> **Honest Disclosure:**
> - **Primary v2 Narration:** [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) uses **`edge-tts 7.4.2` neural TTS** with voice **`en-IN-PrabhatNeural`** (`rate="+8%"`, hyphenated pronunciation map in `video/v2/timeline.json`), `30/30` cues locked `+0.05..+0.15s`, mastered to **`-16.00 LUFS` / `-3.91 dBTP`**, ARN account ID `<REDACTED>` across `402/670` visible frames.
> - **Legacy v1 fallback:** [`video/final_submission.mp4`](video/final_submission.mp4) (`2:37.20`, `en-IN-NeerjaExpressiveNeural`) is preserved untouched.
> - **Step Functions segment (`07b`):** embeds [`video/sfn_workflow_20s.mp4`](video/sfn_workflow_20s.mp4) — a **real CloudWatch Logs execution-trace replay** generated from `backend/statemachine/seating_workflow.asl.json` + redacted `docs/step-functions-run.txt` (**not** an AWS Console screen recording; zero fake Console chrome, `<ACCOUNT_ID>` / `****3818` only).

---

## What You Already Have (v2 Primary)

- **`video/v2/final_submission_v2.mp4`** — primary **`2:53.90` (`173.90s`)** narrated video (`16.60 MiB`, `1920×1080`, `30 fps`, H.264 `yuv420p` `bt709`, `AAC 48 kHz stereo`, **`-16.00 LUFS` / `-3.91 dBTP`**, `A/V diff 0.012s`, `moov` faststart).
- **`video/v2/final_submission_v2.srt`** — sidecar SRT (`39` cues, `<= 2` lines, `<= 41` chars/line, `<= 16.49` CPS, `0` overlaps, `3,733 B`).
- **Own-voice kit (`video/v2/own_voice/`):** `silent_master_v2.mp4` (`12.82 MiB`, silent), `script.md` (30 timed lines), and `mux_own_voice.py` (two-pass `-16 LUFS` muxer, smoke-tested `-0.01s`).
- **`VOICEOVER.md`** — verbatim v2 script (**`362` caption words**, **`133.1 wpm`** active speech / `124.9 wpm` overall).
- **`video/sfn_workflow_20s.mp4`** — standalone `20.00s` CloudWatch Logs Step Functions Express trace replay (`1,147,328 B`, `5/5 SUCCEEDED`).
- **`assets/cover-1280x720.png`** — live-captured video thumbnail / cover image (`605,144 B`).
- *(Legacy v1 archive preserved: `video/final_submission.mp4`, `video/final_submission_captions.srt`, `video/master_silent.mp4`, `assets/video/captions.srt`.)*

> **Already live:** The 8 clips in `assets/video/` and `video/master_silent.mp4` were captured directly against the live Amplify deployment (`https://main.d2q3i7xzaymsbe.amplifyapp.com`, green `API online` chip, zero offline banners). No app re-record is needed unless you want extra scenes!

---

## Part 1 — Optional: Record a 20-Second AWS Step Functions Console Clip (Manual)

AWS Console login cannot be automated, so record this short **20-second** real cloud clip yourself in **OBS Studio** or **Windows Snipping Tool / Game Bar (`Win + G`)**:

1. Open the **AWS Console** and confirm the region selector (top-right) says **`Asia Pacific (Mumbai) ap-south-1`**.
2. Go to **Step Functions → State machines → `SeatingStateMachine-JuGQzEo8Ldy6`** (`arn:aws:states:ap-south-1:<ACCOUNT_ID>:stateMachine:SeatingStateMachine-JuGQzEo8Ldy6`).
3. Click the **Logging** / **CloudWatch Logs** tab (`/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow`) or **Definition → Graph view**:
   - *Tip:* Because Express workflows do not expose `DescribeExecution`/`GetExecutionHistory`, show the **Graph view** alongside CloudWatch Logs — redacted live evidence (`5/5` executions `SUCCEEDED`) is already saved in [`docs/step-functions-run.txt`](docs/step-functions-run.txt) *(local redacted log, gitignored)*.
4. Hit Record (`1920×1080`, 20 seconds) and slowly point your cursor across:
   1. **`CheckMode` → `ValidateSolve` / `ValidateRepair`** (validates input & caps budget at `9.0s`).
   2. **`SolveMap` (`MaxConcurrency: 5`) → `SolveWorker`** (five parallel `1769 MB` Python 3.12 Lambdas).
   3. **`PickBest` → `IsFeasible` (`hv == 0`) → `SavePlan` (DynamoDB) | `ExplainConflict`** (exact conflict path!).
   4. Glance briefly at the **DynamoDB** or **CloudWatch Dashboard (`shaadi-seating-solver-dashboard`)** tab if time permits.
5. Sample 20-second narration to say over this clip:
   > *"Here is the live Express Step Functions workflow in ap-south-1. Validate checks every rule, SolveMap fans out five parallel pure-Python Lambdas, PickBest selects the winning layout for each flavor, and the Choice state routes feasible plans to DynamoDB or infeasible halls to our conflict explainer."*
6. Save this clip as `video/sfn_console_20s.mp4`.

---

## Part 2 — Add Your Own Voiceover (Recommended: `video/v2/own_voice/`)

1. Record your voice in a quiet room reading [`video/v2/own_voice/script.md`](video/v2/own_voice/script.md) (timed to `silent_master_v2.mp4`, **`2:53.90`**).
2. Mux cleanly with automatic two-pass **`-16 LUFS`** normalization and duration check:
   ```bash
   python video/v2/own_voice/mux_own_voice.py path/to/my_voice.wav --output video/v2/final_submission_own_voice.mp4
   ```
3. Or use **Windows Clipchamp** (free, 1080p, no watermark): import `video/v2/own_voice/silent_master_v2.mp4`, record/import your audio, optionally upload `video/v2/final_submission_v2.srt`, and export **1080p**.

*(Legacy v1 manual Clipchamp steps using `video/master_silent.mp4` remain available via git tag `v6-final`.)*

---

## Part 3 — Alternative: OBS Studio (Single-Take Live Recording)

1. Open **OBS Studio** (free, open-source). Settings → Video → Base/Output **`1920×1080`**, `30 fps`, Format **`mp4`** or **`mkv`**.
2. Add **Browser/Window Capture** (your live Amplify URL at `1280×720`/`1920×1080`, incognito/clean toolbar) + **Audio Input Capture** (mic).
3. Follow [`SHOTLIST.md`](SHOTLIST.md) click-by-click while reading [`VOICEOVER.md`](VOICEOVER.md). Keep a second browser tab ready on the **AWS Step Functions** console graph for the 20s hop at `1:52.0`.
4. Stop recording, trim dead air at start/end, check runtime **`≤ 3:00`**.

---

## Part 4 — Upload & Double-Check

- Upload to **YouTube (Unlisted or Public)** or **Loom (Public)** — set thumbnail to **`assets/cover-1280x720.png`**.
- Open the video link in an **incognito browser window** to confirm judges can play it with sound and zero login wall.
- Paste the URL into [`README.md`](README.md) and [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md) before submitting!
