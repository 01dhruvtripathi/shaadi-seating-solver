# Demo Video Guide — Shaadi Seating Solver (`2:50` / `170s`)

Everything needed to record or present the **`v4-win`** demo for **Winter Hacks: WeMakeDevs × AWS Builder Center** — either manually at **1920×1080** or interactively live during judging.

> **Target runtime:** **`2:50` (`170s`)** — strictly under the `3:00` limit.

---

## Canonical Demo Script & Recording Kit

| Asset | Purpose |
| --- | --- |
| [`VOICEOVER.md`](VOICEOVER.md) | **8-scene voiceover script** timed to **`2:50` (`170s`)**, **`372` words** (~131 wpm) — plain language, zero filler. |
| [`SHOTLIST.md`](SHOTLIST.md) | **Manual 1920×1080 click-by-click guide** covering every scene (1–8), OBS/Loom/Game Bar setup, and post-record checks. |
| [`frontend/scripts/record_demo.mjs`](frontend/scripts/record_demo.mjs) | Automated Playwright recorder producing **8 × 1920×1080 `.webm` scene clips** (`assets/video/`), **`assets/video/captions.srt`**, plus `assets/cover-1280x720.png`, `assets/desktop.png`, and `assets/mobile.png`. |
| [`assets/video/captions.srt`](assets/video/captions.srt) | SRT captions synced to `VOICEOVER.md` (`00:00:00,000` → `00:02:50,000`). |

### Running the Automated Clip Recorder

```bash
# Against local backend/preview (auto-spawns isolated servers; zero rebuild needed)
node frontend/scripts/record_demo.mjs

# Against live deployed Amplify URL
BASE_URL="<AMPLIFY_URL_AFTER_DEPLOY>" API_URL="<ApiUrl>" node frontend/scripts/record_demo.mjs
```

*(Note: `ffmpeg` is not installed on this machine, so `record_demo.mjs` writes individual `.webm` clips + `captions.srt` using Playwright's bundled encoder rather than concatenating audio/video. Record voiceover over the clips or record one continuous take using [`SHOTLIST.md`](SHOTLIST.md) and [`VOICEOVER.md`](VOICEOVER.md).)*

---

## Live Judging & Interactive Walkthrough

- **`#judge` (60-second proof view):** Click **`For judges`** in the header (or navigate directly to `<AMPLIFY_URL_AFTER_DEPLOY>#judge` / `http://127.0.0.1:4173/#judge`) and hit **`Run all 6 proofs`** to demonstrate baseline feasibility, `Compare with simple seating`, `Heater Off` conflict math, `Late RSVP` repair (`+5 / 4 moved / 0 frozen` at warm `T28`), and `How this runs on AWS`.
- **`Play demo story`:** Click **`Play demo story`** in the top bar for the built-in 5-step pausable narration bar (`Pause` / `Next` / `Skip`) during live judging or single-take recordings.

---

## 8-Scene Summary (`VOICEOVER.md` Mirror)

| Scene | Time | Duration | Focus |
| ---: | --- | ---: | --- |
| 1 | `0:00–0:15` | 15s | Hook — winter wedding seating pain |
| 2 | `0:15–0:40` | 25s | Load + Solve 400 guests (`3` flavors, EN/हिंदी toggle) |
| 3 | `0:40–1:05` | 25s | Rules held & `Why here?` (`Chacha`/`Mama` feud arc, elders warm, wheelchairs) |
| 4 | `1:05–1:25` | 20s | `Compare with simple seating` (`16` vs `0` hard violations) |
| 5 | `1:25–1:50` | 25s | `Heater Off` conflict (`14` vs `0`, `4` ranked fixes) & `Apply Fix` |
| 6 | `1:50–2:15` | 25s | `Late RSVP` ripple (`+5 / 4 moved / 0 frozen` at `T28`) & `Place cards` preview |
| 7 | `2:15–2:40` | 25s | `How this runs on AWS` panel + Step Functions Express graph (`ap-south-1`) |
| 8 | `2:40–2:50` | 10s | Close + live URL (`<AMPLIFY_URL_AFTER_DEPLOY>`) |

---

## Quick Post-Record Verification

- [ ] Runtime is **`<= 3:00`** (target **`2:50`**).
- [ ] All spoken numbers match the screen (`400` guests, `420` seats, `16` vs `0` hard violations, `14` elders vs `0` with heaters off, `+5` added / `4` moved / `0` frozen moved at warm `T28`, `86` tests, `1,000/1,000` parity, `ap-south-1`).
- [ ] Zero AWS keys, tokens, emails, or personal data appear on screen.
- [ ] Uploaded video link (`<DEMO_VIDEO_URL_AFTER_RECORDING>`) opens cleanly in an **incognito** window (Public or Unlisted) and is recorded in [HUMAN_TODO.md](HUMAN_TODO.md) and [SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md).
