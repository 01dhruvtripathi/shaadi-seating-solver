# Video Rebuild Log (`video` → `v6-video`)

Started: `2026-12-20 11:20:08 +05:30` · Hard stop: `12:49:56 +05:30` (90-minute cap)  
Branch: `video` (from `master` at tag `v6-final` = `b267ea8ade5cd0d01eaa06d1210bb92439fcccd3`)  
Live system: **FROZEN** (`https://main.d2q3i7xzaymsbe.amplifyapp.com`, API `https://m6olxubk19.execute-api.ap-south-1.amazonaws.com`).  
Max live API requests budget: **`60`** (`< 3 req/s`). Fallback `video/final_submission.mp4` untouched.

## Environment Check (`11:20:08 IST`)
- `ffmpeg` & `ffprobe`: `Gyan.FFmpeg 9.1` on `PATH`
- `tesseract`: not installed
- `.venv-dev`: no video libs
- System `py -3.12`: `edge_tts 7.2.7`, `PIL 12.2.0`
- Node `playwright`: `frontend/node_modules/playwright/index.js`
- Tracked `video/` files: `final_submission.mp4` (`16,927,140 B`), `final_submission_captions.srt` (`3,102 B`), `master_silent.mp4` (`7,631,623 B`), `sfn_workflow_20s.mp4` (`1,147,328 B`)
- Unchanged repo app/backend/template/AWS state confirmed.

## Phase Log (`11:20–11:48 IST`)
- **Phase 1 (`11:24 IST`):** Completed deep audit (`VIDEO_AUDIT.md`, `video/audit/v1_tech.json`, `v1_whisper.json`, `sheet_01..03.jpg`). Root causes: inverted pipeline, raw TTS strings (`non-draughty→non roti`, `3.12→3.1 to`, `SolveMap→solve math`, `Kulkarni→kulkani`), `3.41s`/`5.40s`/`4.27s` dead air, `13.72s` frozen `#judge`, black/white/gray flashes, reload spinners, `160.2 wpm` SFN replay, `17` SRT lines `> 42` chars, stale `22 axe` end card.
- **Phase 2 (`11:26 IST`):** Wrote `video/v2/storyboard.md` & `video/v2/timeline.json` (30 cue-locked sentences, pronunciation map, cited sources).
- **Phase 4 (`11:27–11:32 IST`):** Auditioned `en-IN-PrabhatNeural` (**`16/17` WINNER**, `-16.63 LUFS`), `en-IN-NeerjaExpressiveNeural` (`13–14/17`), `en-US-AvaMultilingualNeural` (`11/17`). Rendered `s001..s030.wav` at `rate="+8%"` (`48 kHz` mono, `80 ms` pad, `163.23s` pure speech, `133.1 wpm` caption / `143.7 wpm` spoken). Tweaked `s020` (`five-person`), `s023` (`S-A-M`), `s024` (`Lambda functions`).
- **Phase 3 (`11:29–11:36 IST`):** `video/v2/record_scenes.py` recorded all 7 live scenes + `scene_01_title.png` / `scene_08_close.png` on Attempt 1/2 (`36/58` non-OPTIONS live API reqs, `0` retries, `0` console/HTTP/offline errors). **Product note logged (not fixed):** live `AwsPanel` `.aws-arn-text` shows the 12-digit AWS account ID (`BUG-010`).
- **Phase 5 (`11:36–11:45 IST`):** Redacted all `402/670` visible `.aws-arn-text` frames in `scene_07a` (`<REDACTED>`); built `final_submission_v2.mp4` (`173.90s`, `16.60 MiB`, `30 fps`), `final_submission_v2.srt` (`39` cues), `own_voice/` kit (`mux_own_voice.py` smoke-tested `-0.01s`), and `build_report.json` (`30/30` cues `+0.050s..+0.150s`).
- **Phase 6 (`11:45–11:48 IST`):** `v2_qa.json` (`I=-16.00 LUFS`, `TP=-3.91 dBTP`, `A/V diff 0.012s`, `faststart=True`, `0` clipping, `0` black frames, `0` spinners, `0` overlaps, `max_line_len=41`, `max_cps=16.49`, `0/30` `> 0.15s`, Whisper norm. WER **`5.1%`** vs v1 `12.5%`). Contact sheet `v2_cue_sheet.jpg` & `s025_full.png` inspected visually. Skipped burned-in captions variant (bottom 120px contains real UI).
- **Phase 7 (`11:49–11:55 IST`):** Merged `video` → `master` and pushed tag `v6-video` (`fc006a4`). Caught that the earlier doc script hit `KeyError: 'id'` (`build_report.json` uses `'scene'`), leaving `VOICEOVER.md`, `SHOTLIST.md`, and `DEMO.md`'s body tables on v1 timings. Regenerated `VOICEOVER.md`, `SHOTLIST.md`, and `DEMO.md` verbatim from `video/v2/build_report.json` (`2:53.90`, `362` words, `133.1 wpm` active), keeping `assets/video/captions.srt` and `video/final_submission.mp4` intact as legacy v1 fallback. Re-verified links, secret scan, and `WRITEUP.md` untouched.
