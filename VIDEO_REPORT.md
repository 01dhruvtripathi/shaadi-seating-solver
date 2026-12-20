# Video v2 Report — Frame-Locked Rebuild (`video` → `v6-video`)

**Built & Verified:** `2026-12-20 11:48 +05:30` (well before `12:49:56 IST` cap)  
**Branch:** `video` → `master`, tag **`v6-video`** (from `v6-final` = `b267ea8`) · **Live System:** **FROZEN** (`0` app/backend/AWS edits; **`36/60`** live API requests used during recording)  
**Fallback preserved:** `video/final_submission.mp4` (v1) left completely untouched.

---

## 1. Verdict

**`v2 READY`** — `video/v2/final_submission_v2.mp4` (`173.90s` / `2:53.90`, `16.60 MiB`, `30 fps`, `H.264 bt709`, `AAC 48 kHz` stereo, `-16.00 LUFS`, `TP -3.91 dBTP`, `A/V diff 0.012s`) locks all `30/30` cues within **`+0.050s` to `+0.150s`** with zero black/white flashes, zero reload spinners, zero unredacted account IDs, and `39` viewer-ready SRT cues (`<= 41` chars/line, `<= 16.49` CPS, `0` overlaps).  
*(Transparency note: normalized `faster-whisper base` WER dropped **`12.5% → 5.1%`** — 0.1% above the 5.0% target solely from Whisper `base` homophones such as `"wee chairs"`/`"were mastered"`/`"seats"`; all previously broken domain terms `sheltered seats`, `Python 3.12`, `Kulkarni`, `Chacha`, `SolveMap`, `PickBest`, `T28`, `RSVP`, and `Lambda functions` transcribed cleanly.)*

---

## 2. Root Cause of v1 Timing Problems (from [VIDEO_AUDIT.md](VIDEO_AUDIT.md))

1. **Inverted pipeline:** v1 concatenated raw per-scene Playwright `.webm` clips (each reloading `/` cold, producing black/white/gray flashes and reload spinners, with no cursor) and dropped TTS blocks into fixed windows — causing **`3.41s`**, **`5.40s`**, and **`4.27s`** dead-air gaps, a **`13.72s` frozen `#judge` hold**, and **`160.2 wpm`** rushing on the SFN replay.
2. **No pronunciation map:** Raw `non-draughty`, `Python 3.12`, `SolveMap`, and `Kulkarni` went straight to TTS (`"non roti"`, `"3.1 to"`, `"solve math"`, `"kulkani"`).
3. **Disconnected captions & stale end card:** `17` SRT lines exceeded `42` chars (up to `56`), cue 29 caption diverged from speech, and the end card displayed stale `22 axe`.

---

## 3. Before vs After Comparison (v1 vs v2)

| Metric | v1 (`video/final_submission.mp4`) | v2 (`video/v2/final_submission_v2.mp4`) |
|---|---|---|
| **Duration** | `157.20s` (`2:37.20`) | **`173.90s` (`2:53.90`)** (`< 175.0s` / `< 3:00`) |
| **Frame rate / Size** | `25 fps` · `16.14 MiB` | **`30 fps` `bt709` · `16.60 MiB`** (`< 100 MB`, `faststart`) |
| **A/V duration diff** | `0.00s` | **`0.012s`** (`< 0.1s`) |
| **Max cue sync offset** | Visual-to-speech drifted (white flashes, `#judge` `13.72s` freeze; audio-to-SRT `+0.102s`) | **`+0.150s`** (all 30 cues `+0.050s` to `+0.150s`, inside `[-0.30, +0.50]s`) |
| **Dead air (`>= 1.5s`)** | **`3.41s` + `5.40s` + `4.27s` (`13.08s`+) + 8× `1.64–1.93s`** | **1× `1.622s`** (single `07a→07b` transition; all other gaps `<= 0.913s`) |
| **WPM range (active speech)** | `110.6` – **`160.2 wpm`** *(SFN >160!)* | **`122.4` – `149.0 wpm`** (caption words; overall **`133.1 wpm`** active / `124.9` incl. gaps) |
| **Loudness (`I / TP / LRA`)** | `-16.00 LUFS / -2.17 dBTP / 3.50 LU` | **`-16.00 LUFS / -3.91 dBTP / 2.40 LU`** (`0` clipping) |
| **Whisper `base` norm. WER** | `12.5%` (`non roti`, `3.1 to`, `solve math`, `kulkani`) | **`5.1%`** (all domain terms clean!) |
| **SRT compliance** | `30` cues, **`17` lines `> 42` chars** (max `56`), max `20.0` CPS | **`39` cues, `0` lines `> 42` (max `41`), max `16.49` CPS, `0` overlaps, `0/30` `> 0.15s`** |
| **Visual cursor & rings** | Invisible cursor, 0 highlight rings | **SVG cursor + pulsing marigold ring + smooth glides** |
| **Audit problems left** | `10` logged (`P1..P9` + info) | **`0` remaining** (`0` black/white flashes, `0` spinners, `0` unredacted account IDs, `v6-final` end card) |

*(Burned-in captions variant intentionally skipped: bottom `120px` contains key UI on `s007` (`T15/T21`), `s017` (Fix `#4`), `s022` (`T02` inspector + legend), and `s027` (`SavePlan`/`ExplainConflict`). Ship clean `final_submission_v2.mp4` + sidecar `.srt`!)*

---

## 4. Cue-Locked Sync Proof Table (30/30 PASS — Bounds `[-0.30, +0.50]s`)

| ID | Scene | Cue | Cue Time (s) | Audio Start (s) | Audio End (s) | Offset (s) | Verdict |
|---|---|---|---:|---:|---:|---:|---|
| `s001` | `01_hook` | `s1_title_visible` | `0.000` | `0.150` | `5.040` | **`+0.150`** | PASS |
| `s002` | `01_hook` | `s1_hall_visible` | `5.333` | `5.433` | `13.683` | **`+0.100`** | PASS |
| `s003` | `01_hook` | `s1_door_hover` | `13.783` | `13.883` | `18.423` | **`+0.100`** | PASS |
| `s004` | `02_load_solve` | `s2_ready` | `18.847` | `18.997` | `24.737` | **`+0.150`** | PASS |
| `s005` | `02_load_solve` | `s2_click_demo` | `24.887` | `24.937` | `30.487` | **`+0.050`** | PASS |
| `s006` | `02_load_solve` | `s2_solve_started` | `30.637` | `30.687` | `35.887` | **`+0.050`** | PASS |
| `s007` | `02_load_solve` | `s2_plan_ready` | `35.937` | `36.087` | `41.827` | **`+0.150`** | PASS |
| `s008` | `02_load_solve` | `s2_click_family` | `41.877` | `42.027` | `45.787` | **`+0.150`** | PASS |
| `s009` | `03_rules_held` | `s3_elder_why` | `46.180` | `46.330` | `51.720` | **`+0.150`** | PASS |
| `s010` | `03_rules_held` | `s3_wc_why` | `51.770` | `51.920` | `56.740` | **`+0.150`** | PASS |
| `s011` | `03_rules_held` | `s3_chacha_why` | `56.790` | `56.940` | `61.960` | **`+0.150`** | PASS |
| `s012` | `03_rules_held` | `s3_mama_why` | `62.010` | `62.160` | `68.270` | **`+0.150`** | PASS |
| `s013` | `04_compare` | `s4_compare_open` | `68.680` | `68.780` | `71.630` | **`+0.100`** | PASS |
| `s014` | `04_compare` | `s4_compare_hold` | `71.680` | `71.830` | `76.710` | **`+0.150`** | PASS |
| `s015` | `04_compare` | `s4_compare_solver` | `76.760` | `76.910` | `81.570` | **`+0.150`** | PASS |
| `s016` | `05_heater_off` | `s5_heater_off_click` | `82.047` | `82.147` | `85.197` | **`+0.100`** | PASS |
| `s017` | `05_heater_off` | `s5_conflict_open` | `85.247` | `85.397` | `92.377` | **`+0.150`** | PASS |
| `s018` | `05_heater_off` | `s5_fixes_hover` | `92.427` | `92.577` | `99.127` | **`+0.150`** | PASS |
| `s019` | `06_late_rsvp` | `s6_lock_card` | `99.580` | `99.730` | `104.140` | **`+0.150`** | PASS |
| `s020` | `06_late_rsvp` | `s6_modal_open` | `104.190` | `104.340` | `109.630` | **`+0.150`** | PASS |
| `s021` | `06_late_rsvp` | `s6_preview_click` | `109.730` | `109.830` | `112.770` | **`+0.100`** | PASS |
| `s022` | `06_late_rsvp` | `s6_ripple_visible` | `112.820` | `112.970` | `120.180` | **`+0.150`** | PASS |
| `s023` | `07a_aws_panel` | `s7_aws_open` | `120.680` | `120.830` | `126.680` | **`+0.150`** | PASS |
| `s024` | `07a_aws_panel` | `s7_aws_diagram` | `126.730` | `126.880` | `133.870` | **`+0.150`** | PASS |
| `s025` | `07a_aws_panel` | `s7_aws_timings` | `133.920` | `134.070` | `141.440` | **`+0.150`** | PASS |
| `s026` | `07b_sfn_replay` | `s7_sfn_start` | `142.733` | `142.883` | `147.273` | **`+0.150`** | PASS |
| `s027` | `07b_sfn_replay` | `s7_sfn_map` | `147.323` | `147.473` | `154.213` | **`+0.150`** | PASS |
| `s028` | `07b_sfn_replay` | `s7_sfn_branch` | `154.323` | `154.473` | `159.933` | **`+0.150`** | PASS |
| `s029` | `08_close` | `s8_close_visible` | `160.267` | `160.417` | `167.047` | **`+0.150`** | PASS |
| `s030` | `08_close` | `s8_url_highlight` | `167.117` | `167.267` | `173.237` | **`+0.150`** | PASS |

---

## 5. Voice Choice & Pronunciation

- **Voice selected:** **`en-IN-PrabhatNeural`** (`edge-tts 7.4.2`, `rate="+8%"`, hyphenated pronunciation map in `video/v2/timeline.json`).
- **Audition results (same 60-word test paragraph, Whisper `base`):**
  - **`en-IN-PrabhatNeural` (hyphenated): `16/17` terms clean, native `-16.63 LUFS`** — WINNER.
  - `en-IN-NeerjaExpressiveNeural`: `13–14/17` (`-20.2 LUFS`, heard `Mehendi→Mahendi`, `Sangeet→Sandeet`, `non-drafty→non-rafty`).
  - `en-US-AvaMultilingualNeural`: `11/17` (weak on Indian wedding terms).
- **Remaining minor Whisper `base` notes:** `S-A-M` heard as `"S A"` (acronym M/N nasal confusion in Whisper `base`), plus minor homophones (`wheelchairs→wee chairs`, `seeds→seats`, `Verma sit→were mastered`).

---

## 6. Verified Privacy & Narration Claims

- **Redaction (`scene_07a.webm`):** All `402/670` visible frames tracking `.aws-arn-text` cleanly masked with `<REDACTED>` cream pill; verified visually on `video/v2/qa/frames/s025_full.png` & `v2_cue_sheet.jpg`. Zero unredacted 12-digit account IDs, emails, keys, or tokens anywhere.
- **Sources for every spoken number:** Cited line-by-line in [video/v2/storyboard.md](video/v2/storyboard.md) (`400` guests, `42` tables, `2` heaters/`2` doors/`3` windows, `14/14` warm, `0/110` split, `6` WC × `2` seats, `5` feud pairs, `16` vs `0` naive, `27` split, `14/0` heater-off + `4` fixes, `5`-person Kulkarni / `74`-yr elder / `T28` / `4` moved / `0` locked, `ap-south-1`, `Python 3.12`, `5` parallel seeds, `5`-min warmer, `3` CW alarms, `91` Python tests, `44` UI tests, `0` serious axe).

---

## 7. Deliverables & Own-Voice Kit

- **Primary video (clean):** [video/v2/final_submission_v2.mp4](video/v2/final_submission_v2.mp4) (`16.60 MiB`, `2:53.90`)
- **Sidecar captions:** [video/v2/final_submission_v2.srt](video/v2/final_submission_v2.srt) (`39` cues, `3,733 B`)
- **Own-voice kit:** [video/v2/own_voice/silent_master_v2.mp4](video/v2/own_voice/silent_master_v2.mp4) (`12.82 MiB`), [video/v2/own_voice/script.md](video/v2/own_voice/script.md), [video/v2/own_voice/mux_own_voice.py](video/v2/own_voice/mux_own_voice.py) (smoke-tested exit `0`, `-0.01s` diff)
- **Fallback preserved:** `video/final_submission.mp4` (v1, untouched)
- **Visual proof:** [video/v2/qa/v2_cue_sheet.jpg](video/v2/qa/v2_cue_sheet.jpg)
- **Product observation logged (NOT fixed — frozen system):** `AwsPanel` renders the full 12-digit AWS account ID inside `.aws-arn-text` publicly on the live app (masked in the v2 video only; already tracked as `BUG-010` in [BUGS.md](BUGS.md)).
