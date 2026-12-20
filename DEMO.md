# Demo Video Guide — Shaadi Seating Solver (`2:53.90` frame-locked v2 video)

Everything needed to upload and present the **`v6-video`** demo for **Winter Hacks: WeMakeDevs × AWS Builder Center** — live clips re-recorded at **1920×1080 / 30 fps** against `https://main.d2q3i7xzaymsbe.amplifyapp.com` with visible cursor, marigold highlight rings, `<REDACTED>` ARN ID, and cue-locked narration (`30/30` cues within `+0.05..+0.15s`).

> **Primary upload-ready video:** [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) — **`2:53.90` (`173.90s`, `16.60 MiB`, `1920×1080`, `30 fps`, `h264 bt709`, `aac 48 kHz stereo` `en-IN-PrabhatNeural` at `-16.00 LUFS`)** + sidecar [`video/v2/final_submission_v2.srt`](video/v2/final_submission_v2.srt) (`39` cues, `<= 41` chars/line, `<= 16.49` CPS). Own-voice kit: `video/v2/own_voice/`. Legacy v1 fallback preserved at `video/final_submission.mp4`. Full audit & proof: [`VIDEO_AUDIT.md`](VIDEO_AUDIT.md) · [`VIDEO_REPORT.md`](VIDEO_REPORT.md).

---

## Canonical Demo Script & Recording Kit (`v2`)

| Asset | Purpose |
| --- | --- |
| [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) | Primary upload-ready **`1920×1080 / 30 fps`** video (**`173.90s` / `2:53.90`**, `16.60 MiB`, `h264 bt709`, `aac 48 kHz stereo` `en-IN-PrabhatNeural` at `-16.00 LUFS`, `TP -3.91 dBTP`, ARN account ID redacted). |
| [`video/v2/final_submission_v2.srt`](video/v2/final_submission_v2.srt) | Canonical sidecar captions (**`39` cues**, `3,733 B`, `<= 41` chars/line, `<= 16.49` CPS, `0` overlaps, matched verbatim to v2 audio within `0.15s`). |
| [`video/v2/own_voice/silent_master_v2.mp4`](video/v2/own_voice/silent_master_v2.mp4) | Own-voice silent master (`12.82 MiB`, `2:53.90`) paired with [`video/v2/own_voice/script.md`](video/v2/own_voice/script.md) and [`video/v2/own_voice/mux_own_voice.py`](video/v2/own_voice/mux_own_voice.py). |
| [`video/v2/storyboard.md`](video/v2/storyboard.md) · [`video/v2/timeline.json`](video/v2/timeline.json) | Source-cited storyboard, TTS pronunciation map, and cue-locked timeline (`30/30` cues within `+0.05..+0.15s`). |
| [`video/v2/record_scenes.py`](video/v2/record_scenes.py) · [`video/v2/build_video.py`](video/v2/build_video.py) | Repeatable Playwright recorder (SVG cursor + marigold rings) and cue-locked FFmpeg assembler (`build_report.json`). |
| [`VOICEOVER.md`](VOICEOVER.md) | Verbatim v2 narration script (**`362` caption words**, **`133.1 wpm`** active / `124.9 wpm` incl. pauses). |
| [`SHOTLIST.md`](SHOTLIST.md) | Manual 1920×1080 click-by-click guide synced to v2 scenes if re-recording by hand. |
| [`video/sfn_workflow_20s.mp4`](video/sfn_workflow_20s.mp4) | **`20.00s`** silent Step Functions trace replay (`1,147,328 B`, redacted `****3818`, built from real CloudWatch Logs in `docs/step-functions-run.txt`). |
| [`video/final_submission.mp4`](video/final_submission.mp4) | Legacy **v1 fallback** (`157.20s` / `2:37.20`, preserved untouched; legacy `assets/video/captions.srt` & `video/master_silent.mp4` remain as v1 archive). |

### Re-Building v2

```bash
# Re-record live scenes (capped at 58 API requests; requires isolated video-venv with playwright + edge-tts + faster-whisper)
python video/v2/record_scenes.py

# Re-assemble video/v2/final_submission_v2.mp4 + .srt + own-voice kit
python video/v2/build_video.py
```

---

## Live Judging & Interactive Walkthrough

- **`#judge` (60-second proof view):** Open https://main.d2q3i7xzaymsbe.amplifyapp.com#judge (or click **`For judges`** in the header) and hit **`Run all 6 proofs`** to demonstrate baseline feasibility, `Compare with simple seating`, `Heater Off` conflict math, `Late RSVP` repair (`+5 / 4 moved / 0 frozen` at warm `T28`), and `How this runs on AWS`.
- **`Play demo story`:** Click **`Play demo story`** in the top bar for the built-in 5-step pausable narration bar (`Pause` / `Next` / `Skip`) during live judging or single-take recordings.

---

## v2 Scene Summary (Synced to `VOICEOVER.md` & `video/v2/build_report.json`)

| Scene | Time | Duration | Source | Focus |
| --- | --- | ---: | --- | --- |
| `01_hook` | `0:00.00–0:18.67` | `18.67s` | `scene_01_title.png` + `scene_01.webm` | Title card + winter hall pains (`400` guests, heaters, doors, aisles) |
| `02_load_solve` | `0:18.67–0:46.00` | `27.33s` | `scene_02.webm` | `Try the demo wedding`, real `3.67s` solve wait, `0` broken, `Family-together` |
| `03_rules_held` | `0:46.00–1:08.50` | `22.50s` | `scene_03.webm` | `Why here?` for elder `G072`, WC `G120`, feuding uncles `G001`/`G003` |
| `04_compare` | `1:08.50–1:21.87` | `13.37s` | `scene_04.webm` | `Compare with simple seating` (`16` vs `0` hard rules, `27` split) |
| `05_heater_off` | `1:21.87–1:39.40` | `17.53s` | `scene_05.webm` | `Heater Off` conflict (`14/0` sheltered deficit, `4` fixes) & `Apply Fix` |
| `06_late_rsvp` | `1:39.40–2:00.50` | `21.10s` | `scene_06.webm` | Lock card + `5`-person Kulkarni RSVP + Preview + Ripple (`4` moved, `0` locked, `T28`) |
| `07a_aws_panel` | `2:00.50–2:21.73` | `21.23s` | `scene_07a.webm` (`<REDACTED>`) | `How this runs on AWS` panel, measured timings, cost estimate |
| `07b_sfn_replay` | `2:21.73–2:40.27` | `18.53s` | `video/sfn_workflow_20s.mp4` (`30 fps`) | Step Functions Express trace replay from real CloudWatch Logs |
| `08_close` | `2:40.27–2:53.90` | `13.63s` | `scene_08_close.png` | `v6-final` proof badges, live Amplify URL, public GitHub repo |

---

## Quick Post-Record Verification

- [x] Runtime is **`<= 3:00`** (`video/v2/final_submission_v2.mp4` is **`2:53.90`**).
- [x] All spoken numbers match live/doc sources (`video/v2/storyboard.md`; `30/30` cues locked `+0.05..+0.15s`; `0` black/white flashes, `0` spinners).
- [x] Zero AWS keys, tokens, full account IDs, emails, or personal data appear on screen (`.aws-arn-text` redacted across all `402/670` visible frames in `07a`).
- [ ] Uploaded video link (`<DEMO_VIDEO_URL_AFTER_RECORDING>`) opens cleanly in an **incognito** window (Public or Unlisted) and is recorded in [README.md](README.md) and [SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md).
