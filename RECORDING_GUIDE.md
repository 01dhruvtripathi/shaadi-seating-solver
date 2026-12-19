# Recording Guide — Voiceover & AWS Step Functions Clip

This guide takes you from the live-recorded silent assembled video (`video/master_silent.mp4`, **`2:05.36`**) to a finished **`~2:25`** Winter Hacks submission video (**strictly under `3:00`**) using **free tools only** (zero paid software, zero fake AI narration).

---

## What You Already Have

- **`video/master_silent.mp4`** — all 8 live `1920×1080` scenes concatenated in order (**`2:05.36` / `125.36s`**, `7,631,623 B`, silent H.264/MP4, `yuv420p`, `25 fps`, `0` audio streams, `moov` faststart).
- **`assets/video/captions.srt`** — synced SRT subtitles matching `VOICEOVER.md` verbatim (`8` cues, `0` overlaps, `00:00:00,000 → 00:02:05,360`, `1,914 B`).
- **`VOICEOVER.md`** — crisp **242-word** spoken script (**`115.8 wpm`**, max scene `128.8 wpm`, safely under `140 wpm` on every scene; Scene 8 already uses live URL `https://main.d2q3i7xzaymsbe.amplifyapp.com`).
- **`assets/cover-1280x720.png`** — live-captured video thumbnail / cover image (`605,144 B`).

> **Already live:** The 8 clips in `assets/video/` and `video/master_silent.mp4` were captured directly against the live Amplify deployment (`https://main.d2q3i7xzaymsbe.amplifyapp.com`, green `API online` chip, zero offline banners). No re-record is needed unless you want extra scenes!

---

## Part 1 — Record the 20-Second AWS Step Functions Console Clip (Manual)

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

## Part 2 — Add Your Voiceover (Option A: Windows Clipchamp — Easiest Free Tool)

1. Open **Microsoft Clipchamp** (preinstalled on Windows 11, free tier exports `1080p` with no watermark).
2. Click **Create a new video** → **Import media** → add `video/master_silent.mp4` and `video/sfn_console_20s.mp4`.
3. Drag `master_silent.mp4` onto the timeline. Insert `sfn_console_20s.mp4` right after Scene 7 (`~1:52.0`) — or replace the tail of Scene 7 so the closing URL stays at the end!
4. Click **Record & create → Audio** (or record on your phone/headset in a quiet room and import the `.wav`/`.m4a`).
5. Read [`VOICEOVER.md`](VOICEOVER.md) scene by scene while watching the preview timer (`~120 wpm`, calm and natural — pause briefly between scenes).
6. *(Optional)* Upload `assets/video/captions.srt` under **Captions → Upload captions** (re-time Scene 8 cue by +20s if you inserted the SFN clip before Scene 8).
7. Click **Export → 1080p (HD)**, verify total duration is **under `3:00` (`~2:25`)**, and watch once with headphones!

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
