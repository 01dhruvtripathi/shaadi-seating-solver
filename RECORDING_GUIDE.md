# Recording Guide — Voiceover & AWS Step Functions Clip

This guide takes you from the silent assembled video (`video/master_silent.mp4`, **`2:04.64`**) to a finished **`~2:25`** Winter Hacks submission video (**strictly under `3:00`**) using **free tools only** (zero paid software, zero fake AI narration).

---

## What You Already Have

- **`video/master_silent.mp4`** — all 8 `1920×1080` scenes concatenated in order (`2:04.64`, silent H.264/MP4) *(or the 8 standalone `.webm` clips in `assets/video/` if `ffmpeg` was unavailable)*.
- **`assets/video/captions.srt`** — synced SRT subtitles matching `VOICEOVER.md` verbatim (`00:00:00,000 → 00:02:04,640`).
- **`VOICEOVER.md`** — crisp 247-word spoken script (`118.9 wpm`, safely under `140 wpm` on every scene).
- **`assets/cover-1280x720.png`** — video thumbnail / Devpost cover image.

> **Before recording final video:** deploy AWS first (see [`HUMAN_TODO.md`](HUMAN_TODO.md)), re-run the clips against your live Amplify URL (`BASE_URL=<AMPLIFY_URL> API_URL=<API_URL> node frontend/scripts/record_demo.mjs`), and substitute `<AMPLIFY_URL_AFTER_DEPLOY>` in Scene 8!

---

## Part 1 — Record the 20-Second AWS Step Functions Console Clip (Manual)

AWS Console login cannot be automated, so record this short **20-second** real cloud clip yourself in **OBS Studio** or **Windows Snipping Tool / Game Bar (`Win + G`)**:

1. Open the **AWS Console** and confirm the region selector (top-right) says **`Asia Pacific (Mumbai) ap-south-1`**.
2. Go to **Step Functions → State machines → `shaadi-seating-solver-SeatingStateMachine-...`** (or copy `StateMachineArn` from CloudFormation Outputs).
3. Click the **Executions** tab (note: for Express workflows, open the **CloudWatch Logs** tab or run a fresh solve from your Amplify app and open the **Logging → Execution graph** / **Step Functions console test execution** view showing the green graph!).
   - *Tip:* Because Express workflows don't retain full execution history in the default table for long, open the **Workflow / Definition → Graph view** AND show the recent **CloudWatch Logs Insights** or `aws stepfunctions describe-execution` output (saved in `docs/step-functions-run.txt` after you run Step 3!).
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
3. Drag `master_silent.mp4` onto the timeline. Insert `sfn_console_20s.mp4` right after Scene 7 (`~1:52.8`) — or replace the tail of Scene 7 so the closing URL stays at the end!
4. Click **Record & create → Audio** (or record on your phone/headset in a quiet room and import the `.wav`/`.m4a`).
5. Read [`VOICEOVER.md`](VOICEOVER.md) scene by scene while watching the preview timer (`~120 wpm`, calm and natural — pause briefly between scenes).
6. *(Optional)* Upload `assets/video/captions.srt` under **Captions → Upload captions** (re-time Scene 8 cue by +20s if you inserted the SFN clip before Scene 8).
7. Click **Export → 1080p (HD)**, verify total duration is **under `3:00` (`~2:25`)**, and watch once with headphones!

---

## Part 3 — Alternative: OBS Studio (Single-Take Live Recording)

1. Open **OBS Studio** (free, open-source). Settings → Video → Base/Output **`1920×1080`**, `30 fps`, Format **`mp4`** or **`mkv`**.
2. Add **Browser/Window Capture** (your live Amplify URL at `1280×720`/`1920×1080`, incognito/clean toolbar) + **Audio Input Capture** (mic).
3. Follow [`SHOTLIST.md`](SHOTLIST.md) click-by-click while reading [`VOICEOVER.md`](VOICEOVER.md). Keep a second browser tab ready on the **AWS Step Functions** console graph for the 20s hop at `1:52`.
4. Stop recording, trim dead air at start/end, check runtime **`≤ 3:00`**.

---

## Part 4 — Upload & Double-Check

- Upload to **YouTube (Unlisted or Public)** or **Loom (Public)** — set thumbnail to **`assets/cover-1280x720.png`**.
- Open the video link in an **incognito browser window** to confirm judges can play it with sound and zero login wall.
- Paste the URL into [`README.md`](README.md) and [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md) before submitting!
