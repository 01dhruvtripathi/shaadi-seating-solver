# Demo Video Guide — Shaadi Seating Solver (`2:53.90` frame-locked v2 video)

Everything needed to upload and present the **`v6-video`** demo for **Winter Hacks: WeMakeDevs × AWS Builder Center** — live clips re-recorded at **1920×1080 / 30 fps** against `https://main.d2q3i7xzaymsbe.amplifyapp.com` with visible cursor, marigold highlight rings, `<REDACTED>` ARN ID, and cue-locked narration (`30/30` cues within `+0.05..+0.15s`).

> **Primary upload-ready video:** [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) — **`2:53.90` (`173.90s`, `16.60 MiB`, `1920×1080`, `30 fps`, `h264 bt709`, `aac 48 kHz stereo` `en-IN-PrabhatNeural` at `-16.00 LUFS`)** + sidecar [`video/v2/final_submission_v2.srt`](video/v2/final_submission_v2.srt) (`39` cues, `<= 41` chars/line, `<= 16.49` CPS). Own-voice kit: `video/v2/own_voice/`. Legacy v1 fallback preserved at `video/final_submission.mp4`. Full audit & proof: [`VIDEO_AUDIT.md`](VIDEO_AUDIT.md) · [`VIDEO_REPORT.md`](VIDEO_REPORT.md).

---

## Canonical Demo Script & Live Recording Kit

| Asset | Purpose |
| --- | --- |
| [`video/final_submission.mp4`](video/final_submission.mp4) | Ready-to-upload **`1920×1080`** narrated video (**`157.20s` / `2:37.20`**, `16,927,140 B`, `aac 48 kHz stereo` `edge-tts` narration + `mov_text` captions) + [`video/final_submission_captions.srt`](video/final_submission_captions.srt) (`30` cues, `3,102 B`). |
| [`video/sfn_workflow_20s.mp4`](video/sfn_workflow_20s.mp4) | **`20.00s`** silent Step Functions trace replay (`1,147,328 B`, built from real redacted CloudWatch Logs in `docs/step-functions-run.txt`). |
| [`video/master_silent.mp4`](video/master_silent.mp4) | Concatenated live **`1920×1080`** silent master (`h264`, `yuv420p`, `25 fps`, **`125.36s`**, **`7,631,623 B`**, `0` audio streams, `moov` faststart). |
| [`VOICEOVER.md`](VOICEOVER.md) | **8-scene voiceover script** synced verbatim to live clips (**`125.36s`**, **`242` words**, **`115.8 wpm`**, max `128.8 wpm`, live URL in Scene 8). |
| [`assets/video/captions.srt`](assets/video/captions.srt) | Synced SRT captions (`8` cues, `0` overlaps, `00:00:00,000` → `00:02:05,360`, **`1,914 B`**). |
| [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md) | Free-tools guide (Clipchamp / OBS) for adding your voiceover + manual **20s AWS Step Functions console clip**. |
| [`SHOTLIST.md`](SHOTLIST.md) | Manual 1920×1080 click-by-click guide for single-take live recording if preferred. |
| [`frontend/scripts/record_demo.mjs`](frontend/scripts/record_demo.mjs) | Automated Playwright recorder template (note: its SRT regex expects integer `MM:SS`, whereas `VOICEOVER.md` uses fractional `MM:SS.d` timings). |

### Re-Recording Against a Different URL

```bash
BASE_URL="https://main.d2q3i7xzaymsbe.amplifyapp.com" API_URL="https://m6olxubk19.execute-api.ap-south-1.amazonaws.com" node frontend/scripts/record_demo.mjs
```

---

## Live Judging & Interactive Walkthrough

- **`#judge` (60-second proof view):** Open https://main.d2q3i7xzaymsbe.amplifyapp.com#judge (or click **`For judges`** in the header) and hit **`Run all 6 proofs`** to demonstrate baseline feasibility, `Compare with simple seating`, `Heater Off` conflict math, `Late RSVP` repair (`+5 / 4 moved / 0 frozen` at warm `T28`), and `How this runs on AWS`.
- **`Play demo story`:** Click **`Play demo story`** in the top bar for the built-in 5-step pausable narration bar (`Pause` / `Next` / `Skip`) during live judging or single-take recordings.

---

## 8-Scene Summary (Synced to Live Clips & `VOICEOVER.md`)

| Scene | Real Time | Duration | Clip (`assets/video/`) | Focus |
| ---: | --- | ---: | --- | --- |
| 1 | `0:00.0–0:08.6` | 8.60s | `01_problem_hook.webm` | Hook — winter wedding seating pain |
| 2 | `0:08.6–0:21.6` | 13.04s | `02_load_and_solve.webm` | Load + Solve 400 guests (`3` flavors, EN/हिंदी toggle) |
| 3 | `0:21.6–0:34.6` | 13.00s | `03_rules_held_why_here.webm` | Rules held & `Why here?` (`Chacha`/`Mama` feud arc, elders warm, wheelchairs) |
| 4 | `0:34.6–0:46.5` | 11.84s | `04_compare_before_after.webm` | `Compare with simple seating` (`16` vs `0` hard violations) |
| 5 | `0:46.5–1:04.6` | 18.16s | `05_heater_off_conflict.webm` | `Heater Off` conflict (`14` vs `0`, `4` ranked fixes) & `Apply Fix` |
| 6 | `1:04.6–1:23.8` | 19.12s | `06_late_rsvp_ripple.webm` | `Late RSVP` ripple (`+5 / 4 moved / 0 frozen` at `T28`) & `Place cards` preview |
| 7 | `1:23.8–1:52.0` | 28.28s | `07_aws_panel.webm` | `How this runs on AWS` panel, cost & `#judge` (`ap-south-1`) |
| 8 | `1:52.0–2:05.4` | 13.32s | `08_close.webm` | Close + live URL (`https://main.d2q3i7xzaymsbe.amplifyapp.com`) |

---

## Quick Post-Record Verification

- [x] Runtime is **`<= 3:00`** (`video/v2/final_submission_v2.mp4` is **`2:53.90`**).
- [ ] All spoken numbers match the screen (`400` guests, `42` tables / `420` seats, `16` vs `0` hard violations, `14` elders vs `0` with heaters off, `+5` added / `4` moved / `0` frozen moved at warm `T28`, over `90` tests, `1,000/1,000` parity, `ap-south-1`).
- [ ] Zero AWS keys, tokens, full account IDs, emails, or personal data appear on screen.
- [ ] Uploaded video link (`<DEMO_VIDEO_URL_AFTER_RECORDING>`) opens cleanly in an **incognito** window (Public or Unlisted) and is recorded in [README.md](README.md) and [SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md).
