# Voiceover Script — Shaadi Seating Solver (Synced to Live Clip Durations: `2:05.36`)

8 scenes synced directly to the **exact measured lengths** of the live-recorded `assets/video/01_*.webm` – `08_*.webm` clips (**`125.36s` / `2:05.36`** total). Every scene is written to fit comfortably **under 140 words/minute** (`115.8` wpm overall). Pair with a **20-second manual AWS Step Functions console recording** (see [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md)) for a final video of **~`2:25`** (safely under the 3:00 limit).

| Scene | Clip File | Real Time | Duration | Spoken Words | Pace (wpm) | Focus |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `01_problem_hook.webm` | `0:00.0–0:08.6` | 8.60s | 15 | 105 | Hook — winter wedding pain |
| 2 | `02_load_and_solve.webm` | `0:08.6–0:21.6` | 13.04s | 28 | 129 | Load + solve 400 guests |
| 3 | `03_rules_held_why_here.webm` | `0:21.6–0:34.6` | 13.00s | 27 | 125 | Rules held & Why here? |
| 4 | `04_compare_before_after.webm` | `0:34.6–0:46.5` | 11.84s | 25 | 127 | Before / after compare |
| 5 | `05_heater_off_conflict.webm` | `0:46.5–1:04.6` | 18.16s | 37 | 122 | Heater-off conflict & fix |
| 6 | `06_late_rsvp_ripple.webm` | `1:04.6–1:23.8` | 19.12s | 31 | 97 | Late RSVP ripple & place cards |
| 7 | `07_aws_panel.webm` | `1:23.8–1:52.0` | 28.28s | 56 | 119 | AWS panel, cost & `#judge` |
| 8 | `08_close.webm` | `1:52.0–2:05.4` | 13.32s | 23 | 104 | Close + live URL |
| **Total** | **`video/master_silent.mp4`** | **`0:00.0–2:05.4`** | **`125.36s`** | **242** | **116** | *(+ ~20s manual SFN clip = ~`2:25`)* |

---

### Scene 1 — Hook (`0:00.0–0:08.6`, 8.60s)

Winter weddings make seating 400 guests brutal: cold elders, wheelchairs, feuding uncles, and late RSVPs.

### Scene 2 — Load & Solve (`0:08.6–0:21.6`, 13.04s)

Forty-two tables, two heaters, doors, and windows. Click Try the demo wedding and five parallel runs return three valid plans with zero rules broken — plus English and Hindi.

### Scene 3 — Rules Held / Why Here (`0:21.6–0:34.6`, 13.00s)

Search Chacha to open Why here? See the exact feud arc separating both uncles, all fourteen elders warm, and six wheelchair guests on the central accessible aisle.

### Scene 4 — Before / After Compare (`0:34.6–0:46.5`, 11.84s)

Compare against naive list-order seating: simple seating breaks sixteen hard rules and splits twenty-seven families. Our solver breaks zero and keeps all fourteen elders warm.

### Scene 5 — Heater-Off Conflict (`0:46.5–1:04.6`, 18.16s)

Turn both heaters off to stress-test reality. Instead of a broken chart, the solver shows the exact shortfall — fourteen elders need non-draughty seats, zero available — then ranks four fixes. One click restores heaters and clears every break.

### Scene 6 — Late RSVP Ripple (`1:04.6–1:23.8`, 19.12s)

Lock printed cards, then add the late five-guest Kulkarni family. Preview who moves first. Repair keeps them together at warm table T28 by moving only four guests and zero locked cards.

### Scene 7 — AWS Panel & `#judge` (`1:23.8–1:52.0`, 28.28s)

Open How this runs on AWS to trace the ap-south-1 pipeline: Amplify, throttled HTTP API, pure-stdlib Python 3.12 Lambdas, Step Functions Express fanning out five parallel seeds, DynamoDB single-table storage, EventBridge warmer, and CloudWatch alarms — plus real stage timings and estimated cost. Then open the judge page to verify all six live proofs in one click.

### Scene 8 — Close (`1:52.0–2:05.4`, 13.32s)

Over ninety automated tests, exact rule parity, and zero serious accessibility issues. Try Shaadi Seating Solver live at https://main.d2q3i7xzaymsbe.amplifyapp.com — keeping every family warm.
