# Video Audit — v1 (`video/final_submission.mp4`)

**Audited:** `2026-12-20 11:24 +05:30` · **Branch:** `video` (`v6-final` = `b267ea8`)  
**Audited artifacts:** `video/final_submission.mp4` (`16,927,140 B`), `video/master_silent.mp4` (`7,631,623 B`), `video/sfn_workflow_20s.mp4` (`1,147,328 B`), `video/final_submission_captions.srt` (`3,102 B`), `assets/video/captions.srt` (`1,914 B`), `VOICEOVER.md`.  
**Visual evidence:** `video/audit/sheet_01.jpg`, `sheet_02.jpg`, `sheet_03.jpg`, `51` full-1080p scene-change PNGs (`sc_01..sc_17`), `5` SFN 1080p PNGs (`sfn_{00,05,10,15,19}s`).  
**Speech evidence method:** **`faster-whisper 1.2.1` (`base`, `cpu`, `int8`, `word_timestamps=True`)** on raw `16 kHz` mono PCM WAV (`%TEMP%\video-audit\v1_16k.wav`, `10.8s`, `23` segments / `313` words → `video/audit/v1_whisper.json`), cross-checked with `ffmpeg silencedetect` (`-35dB, d=0.4s`) acoustic speech onsets (sub-20 ms accuracy). No leftover TTS source segments existed in repo or `%TEMP%`.

---

## 1. Technical Facts (`ffprobe` + `ffmpeg`)

| File | Size | Duration | Video | Audio / Subtitles | Bitrate | `faststart` |
|---|---:|---:|---|---|---:|---|
| `video/final_submission.mp4` | `16,927,140 B` | **`157.20s`** (`2:37.20`) | H.264 High, `1920×1080`, `yuv420p`, `25 fps` | AAC LC `48 kHz` stereo (`159.8 kbps`) + `mov_text` (`153.78s`) | `861.4 kbps` | `True` (`moov=32`) |
| `video/master_silent.mp4` | `7,631,623 B` | `125.36s` | H.264 High, `1920×1080`, `yuv420p`, `25 fps` | none | `487.0 kbps` | `True` (`moov=32`) |
| `video/sfn_workflow_20s.mp4` | `1,147,328 B` | `20.00s` | H.264 High, `1920×1080`, `yuv420p`, `25 fps` | none | `458.9 kbps` | `True` (`moov=32`) |

- **Loudness (`loudnorm`):** `I=-16.00 LUFS`, `TP=-2.17 dBTP`, `LRA=3.50 LU`, `thresh=-26.17` (PASS).
- **Clipping / pops (`astats`):** Peak `-2.19 dBFS`, RMS `-19.65 dBFS`, DC offset `0.000000`, Flat factor `0.000000` (0 clipping, 0 pops across ±0.25s of all 17 scene cuts).
- **10s window RMS:** steady `-18.50` to `-20.06 dB` during speech; dips to `-21.77 dB` (`80–90s` dead air) and `-22.44 dB` (`150–157.2s` tail).
- **Silences (`-35dB, >=0.4s`, `20` events):** worst = **`0.00–3.41s` (`3.41s`)**, **`83.85–89.26s` (`5.40s`)**, **`152.93–157.20s` (`4.27s`)**, plus 8 scene-boundary pauses of `1.64–1.93s`.
- **Frozen frames (`freezedetect -60dB, >=1.5s`):** **`22` static holds** in `final_submission.mp4`; worst = **`104.20–117.92s` (`13.72s` frozen `#judge` screen!)** and `5.00–12.80s` (`7.80s`). `sfn_workflow_20s.mp4` holds `17.00–20.00s` (intended final `5/5 SUCCEEDED`).
- **Privacy (`sfn_workflow_20s.mp4`):** Inspected `sfn_15s.png` at full 1080p — **CLEAN**: `Account ****3818`, `<ACCOUNT_ID>` redacted inside CloudWatch panel, **0 emails, 0 tokens, 0 access keys, 0 PII**.
- **`edge-tts` version mismatch noted:** System `py -3.12` has `edge_tts 7.2.7` (docs claimed `7.4.2`; isolated `%TEMP%\video-venv` installed `7.4.2`).

---

## 2. Scene-by-Scene Sync Table (v1)

*(Acoustic speech onset minus SRT cue start averaged `+0.077s`, range `+0.060s` to `+0.102s` — caption-to-audio start was tight, whereas **visual-to-speech pacing** suffered from reloads, white flashes, spinners, and dead air.)*

| Time Range | On Screen (`sheet_01..03.jpg`) | Spoken Narration (SRT Cues) | WPM | Visual/Speech Offset & Notes | Verdict |
|---|---|---|---:|---|---|
| `00:00.0–00:03.4` | Pitch-black frame (`00:00.0`, mean `1.0`) → title card (`00:02.0`) | *(silence)* | `0` | **`3.41s` dead air** + black first frame | **FAIL (c)** |
| `00:03.4–00:12.8` | Spinner reload (`00:04.0`) → baseline hall → brief Hindi flash (`00:12.0`) | Cues 1–2: *"Winter weddings make seating 400 guests brutal..."* | `110.6` | Spinner during hook; `7.80s` freeze; `late RSVPs` heard as `"Leita SVPS"` | **FAIL (c, e, l)** |
| `00:12.8–00:26.4` | **Pure WHITE flash (`sc_02_at`, mean `255.0`)** → Try demo / flavors → EN/HI | Cues 3–5: *"Forty-two tables... five parallel runs... English and Hindi."* | `139.3` | White flash at cut; no visible cursor; EN/HI toggle flashed briefly | **FAIL (a, f)** |
| `00:26.4–00:39.4` | Spinner (`00:28.0`) → Chacha/Nani search → `Why here?` → **white flash (`00:34.0`)** | Cues 6–8: *"Search Chacha... feud arc... 14 elders warm... 6 wheelchair..."* | `144.5` | Reload spinner mid-scene; `feud arc`→`"few dark"`, `aisle`→`"line"` | **FAIL (c, f, l)** |
| `00:39.4–00:51.7` | **Pure WHITE flash (`sc_03_at`)** → spinner (`00:40.0`) → Compare (`00:48.0`) | Cues 9–11: *"Compare against naive... sixteen hard rules..."* | `146.9` | Spinner before Compare; `naive`→`"knife"` | **FAIL (c, g)** |
| `00:51.7–01:09.7` | **Pure WHITE flash (`sc_04_at`)** → Heater Off → ConflictPanel (`01:02–01:04`) | Cues 12–15: *"Turn both heaters off... non-draughty seats..."* | `137.4` | **`"non-draughty"` mispronounced as `"non roti"`!** White flash at `00:58.0` | **FAIL (l)** |
| `01:09.7–01:29.2` | **Pure WHITE flash (`sc_07_at`)** → spinner (`01:00–01:18`) → Late RSVP (`01:08–01:16`) | Cues 16–18: *"Lock printed cards... Kulkarni family... T28..."* | `142.1` | **`5.40s` dead air (`83.85–89.26s`)!** `"Kulkarni"`→`"kulkani"` | **FAIL (c, l)** |
| `01:29.2–01:58.0` | AWS panel (`01:26.0`!) → **`#judge` frozen `13.72s` (`01:28–01:44`)** → **gray flash (`sc_14_at`)** | Cues 19–23: *"Open How this runs on AWS... Python 3.12 Lambdas..."* | `139.4` | **`"Python 3.12"` → `"Python 3.1 to"`!** AWS panel flashed briefly while `#judge` held `13.72s`! | **FAIL (a, e, l)** |
| `01:58.0–02:20.3` | `sfn_workflow_20s.mp4` replay (`20.00s`, clean 1080p) | Cues 24–27: *"Express Step Functions... SolveMap... PickBest..."* | **`160.2`** | **Exceeds `160 wpm` limit!** `"SolveMap"`→`"solve math"` | **FAIL (d, l)** |
| `02:20.3–02:37.2` | Spinner (`02:22.0`) → brief Place Cards modal (`02:30.0`) → stale end card (`02:36.0`) | Cues 28–30: *"Over ninety automated tests... live at [link]..."* | `127.6` | Caption cue 29 shows URL while audio says `"link on screen"`; stale `22 axe` badge; `4.27s` tail silence | **FAIL (c, g, i, k)** |

---

## 3. Problem List (Severity & Root Cause)

| # | Check | Timestamp | Sev | Issue | Likely Cause |
|---|---|---|---|---|---|
| P1 | (l) | `01:01`, `01:36`, `02:06`, `01:13` | **High** | TTS mispronunciations caught by Whisper (`WER 12.5%`): `"non-draughty"→"non roti"`, `"Python 3.12"→"3.1 to"`, `"SolveMap"→"solve math"`, `"Kulkarni"→"kulkani"` | Raw technical/UK-spelled text fed to TTS with no pronunciation respelling map |
| P2 | (c) | `00:00–00:03.4`, `01:23.8–01:29.3`, `02:32.9–02:37.2` | **High** | Dead air > 1.5 s: `3.41s` intro, **`5.40s` mid-video gap**, `4.27s` tail, plus 8 pauses `1.64–1.93s` | Audio blocks padded inside pre-rendered clip durations instead of cue-locked timeline |
| P3 | (c, g) | `00:00.0`, `00:12.8`, `00:39.1`, `00:51.4`, `00:69.7`, `02:20.8` | **High** | Black opening frame, 4 solid pure-WHITE flashes (`mean=255`), 1 solid gray flash (`mean=41`), and 6 reload-spinner segments | Per-scene Playwright contexts recorded from cold navigation `/` without trimming load frames |
| P4 | (e) | `01:26–01:44` | **High** | AWS panel flashed away quickly while `#judge` froze statically for **`13.72s`** during AWS narration | Narration for AWS architecture ran over a static `#judge` screen |
| P5 | (d) | `01:58.5–02:20.3` | **Med** | SFN replay narration rushed at **`160.2 wpm`** (exceeds 160 wpm cap) | 4 dense sentences crammed into fixed 20s replay |
| P6 | (f) | Entire video | **Med** | Invisible mouse cursor & abrupt jumps; viewer cannot follow clicks | No cursor overlay or highlight ring injected during recording |
| P7 | (i) | Entire SRT + `02:27.9` | **Med** | `17` SRT lines exceed `42` chars (up to `56`); cue 29 caption shows URL while audio says `"link on screen"`; `assets/video/captions.srt` has `365`-char wall-of-text lines | Unwrapped SRT generation disconnected from spoken TTS text |
| P8 | (k) | `02:36.0` | **Med** | Stale end card displays `22 axe · 0 serious` (current live verified count is `31/31` live + `22/22` local, Lighthouse `100/83`) | v1 rendered prior to `v6-final` bug hunt |
| P9 | (g) | `00:12.0`, `02:30.0` | **Low** | Random ~1s Hindi flash inside Scene 2 and ~1s Place Cards modal during closing | Extra UI toggles stuffed inside unrelated scenes |
| P10 | (m) | Total `157.20s` | **OK** | Under 3:00 (`180s`), though dead air wastes `13+` seconds that could showcase clearer live flows | — |

---

## 4. Root-Cause Summary

1. **Inverted pipeline:** v1 recorded 8 standalone Playwright `.webm` clips first (each reloading `/` cold, producing white flashes and loading spinners, with no cursor overlay and arbitrary waits), concatenated them into `master_silent.mp4`, and then tried to fit TTS audio blocks into fixed clip windows — causing `3.41s`/`5.40s`/`4.27s` dead air, `13.72s` static holds, and `160.2 wpm` rushing during the SFN replay.
2. **Zero pronunciation tuning:** Technical strings (`Python 3.12`, `SolveMap`) and UK/Indian words (`non-draughty`, `Kulkarni`, `RSVPs`) went straight to TTS without phonetic respelling, driving `12.5%` Whisper WER.
3. **Disconnected captions & stale assets:** SRT wrapping exceeded 42 chars on 17 lines, diverged from audio on cue 29, and reused pre-`v6-final` end-card numbers.

**v2 Fix Architecture:** Write a cue-locked `timeline.json` first → record fresh live scenes with injected cursor, highlight rings, deliberate hover/holds, and pre-warmed API → render per-sentence WAVs with auditioned TTS + pronunciation respelling (trimming silences to 80 ms) → drive `build_video.py` mathematically from real cue timestamps + exact WAV durations (`[-0.3, +0.5]s` guaranteed), 0.25s clean fades, 30 fps, `-16 LUFS`, and SRT generated verbatim from the same sentence timings (max 2 lines, max 42 chars/line, max 17 CPS).
