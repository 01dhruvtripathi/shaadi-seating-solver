# Manual Recording Shotlist — 1920×1080 (`2:53.90` v2 Timeline)

> **Primary v2 video ready:** [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) (`2:53.90`, `30 fps`, cue-locked via [`video/v2/record_scenes.py`](video/v2/record_scenes.py) + [`video/v2/build_video.py`](video/v2/build_video.py); see [`VIDEO_REPORT.md`](VIDEO_REPORT.md)). Own-voice kit: [`video/v2/own_voice/silent_master_v2.mp4`](video/v2/own_voice/silent_master_v2.mp4) + [`video/v2/own_voice/script.md`](video/v2/own_voice/script.md) + [`video/v2/own_voice/mux_own_voice.py`](video/v2/own_voice/mux_own_voice.py). Use the click path below only if re-recording manually.

Companion click-by-click guide to [`VOICEOVER.md`](VOICEOVER.md) at **1920×1080, 30 fps**.

## Pre-Flight Setup
- Open Chrome/Edge at **1920×1080**, **100% zoom**, bookmarks bar hidden (`Ctrl+Shift+B`), Do Not Disturb **ON**.
- Live site: `https://main.d2q3i7xzaymsbe.amplifyapp.com` (pre-warm once with `Try the demo wedding` before recording so there is no cold-start delay).
- Optional live AWS tabs: Step Functions `SeatingStateMachine-JuGQzEo8Ldy6` (`ap-south-1`) and CloudWatch Logs `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow`.
- Mask/avoid displaying AWS account IDs (e.g. `.aws-arn-text` in `AwsPanel`), emails, tokens, or personal data.

---

## Scene-by-Scene Click Path (Synced to v2)

### `01_hook` — Hook & Who It Is For (`0:00.00–0:18.67`, `18.67s`)
1. Show title card (`video/v2/clips/scene_01_title.png`, ~`5.3s`), then transition to the solved baseline floor plan overview.
2. Slowly glide over patio heaters (`H1`, `H2`), accessible aisle, and entrance doors (`D1`, `D2`).

### `02_load_solve` — Load Demo & Solve (`0:18.67–0:46.00`, `27.33s`)
1. Start on ready Welcome ribbon (`Baseline · Ready`). Hover **`Try the demo wedding`**, then click it.
2. Record the **real solve wait** uncut (do not trim it). Hold `0 Hard Violations` / `14/14 Warm` summary.
3. Click **`Family-together`** tab to show `0` split families (`110` total).

### `03_rules_held` — Rules Held & Why Here (`0:46.00–1:08.50`, `22.50s`)
1. Search `G072` → open **`Why here?`** (warm zone near patio heater).
2. Search `G120` → open **`Why here?`** (wheelchair accessible aisle table `T21`, 2 seats).
3. Search `Chacha` → click `G001` **Ramesh Sharma** to show the dashed feud arc, then `G003` **Suresh Verma**.

### `04_compare` — Compare With Simple Seating (`1:08.50–1:21.87`, `13.37s`)
1. Click **`Compare with simple seating`**.
2. Hold on the chart comparing Simple (`16` hard rules broken, `27` families split) vs Optimizer (`0` broken, `14/14` elders warm).

### `05_heater_off` — Heater-Off Conflict & Fix (`1:21.87–1:39.40`, `17.53s`)
1. Switch to **`Heater Off · Infeasible`** and click **`Solve Seating`**.
2. Hold on Conflict panel (`14` elders need sheltered seats, `0` available, `4` ranked fixes). Hover fixes, then click **`Apply Fix: Turn Heaters On`**.

### `06_late_rsvp` — Late RSVP Minimal-Disruption Repair (`1:39.40–2:00.50`, `21.10s`)
1. Click `G001` → click **`Freeze / Printed Card`** (elders remain auto-locked too).
2. Click **`+ Late RSVP`** → **`Use Demo Family of 5`** (Kulkarni family, Pooja age `74`).
3. Click **`Preview who moves`**, then **`Seat 5 Guests & Repair`**. Hold on Ripple Diff (`+5 Added`, `4 Moved`, `0 Frozen Moved`, warm table `T28`).

### `07a_aws_panel` — Where AWS Fits: App Panel (`2:00.50–2:21.73`, `21.23s`)
1. Click **`How this runs on AWS`**. Hold on the inline SVG pipeline, measured stage timings, and cost estimate table.
2. Redact the 12-digit AWS account ID inside `.aws-arn-text` before publishing any screen recording.

### `07b_sfn_replay` — Step Functions Express Trace Replay (`2:21.73–2:40.27`, `18.53s`)
1. Splice [`video/sfn_workflow_20s.mp4`](video/sfn_workflow_20s.mp4) (`30 fps` conversion, account ID redacted `****3818` from real CloudWatch Logs): `ValidateSolve` → `SolveMap` (5 parallel seeds) → `PickBest` → `IsFeasible` Choice → `SavePlan` / `ExplainConflict`.

### `08_close` — Close & Live Links (`2:40.27–2:53.90`, `13.63s`)
1. Hold closing card (`video/v2/clips/scene_08_close.png`): `91/91 pytest`, `44/44 Vitest`, `1,000/1,000 parity`, `31/31 live axe (0 crit/ser/mod)`, `Lighthouse 100 Desktop / 100 A11y`, live Amplify URL, public GitHub URL.

---

## Post-Record Checks
- Runtime **`<= 3:00`** (v2 is **`2:53.90`** / `173.90s`).
- Audio **`-16 LUFS`**, true peak `< -1.5 dBTP`, `48 kHz` stereo AAC (`192k`).
- Upload clean MP4 + sidecar [`video/v2/final_submission_v2.srt`](video/v2/final_submission_v2.srt) (Public or Unlisted) and verify in an incognito window.
