# Voiceover Script — Shaadi Seating Solver (Synced to Real Clip Durations: `2:04.64`)

8 scenes synced directly to the **exact measured lengths** of `assets/video/01_*.webm` – `08_*.webm` (**`124.64s` / `2:04.64`** total). Every scene is written to fit comfortably **under 140 words/minute** (`118.9` wpm overall). Pair with a **20-second manual AWS Step Functions console recording** (see [`RECORDING_GUIDE.md`](RECORDING_GUIDE.md)) for a final video of **~`2:25`** (safely under the 3:00 limit).

| Scene | Clip File | Real Time | Duration | Spoken Words | Pace (wpm) | Focus |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `01_problem_hook.webm` | `0:00.0–0:07.0` | 7.00s | 15 | 129 | Hook — winter wedding pain |
| 2 | `02_load_and_solve.webm` | `0:07.0–0:21.4` | 14.44s | 28 | 116 | Load + solve 400 guests |
| 3 | `03_rules_held_why_here.webm` | `0:21.4–0:34.8` | 13.40s | 27 | 121 | Rules held & Why here? |
| 4 | `04_compare_before_after.webm` | `0:34.8–0:46.9` | 12.08s | 25 | 124 | Before / after compare |
| 5 | `05_heater_off_conflict.webm` | `0:46.9–1:08.6` | 21.68s | 43 | 119 | Heater-off conflict & fix |
| 6 | `06_late_rsvp_ripple.webm` | `1:08.6–1:24.8` | 16.24s | 31 | 115 | Late RSVP ripple & place cards |
| 7 | `07_aws_panel.webm` | `1:24.8–1:52.8` | 27.96s | 56 | 120 | AWS panel, cost & `#judge` |
| 8 | `08_close.webm` | `1:52.8–2:04.6` | 11.84s | 22 | 112 | Close + live URL slot |
| **Total** | **`video/master_silent.mp4`** | **`0:00.0–2:04.6`** | **`124.64s`** | **247** | **119** | *(+ ~20s manual SFN clip = ~`2:25`)* |

---

### Scene 1 — Hook (`0:00.0–0:07.0`, 7.00s)

Winter weddings make seating 400 guests brutal: cold elders, wheelchairs, feuding uncles, and late RSVPs.

### Scene 2 — Load & Solve (`0:07.0–0:21.4`, 14.44s)

Forty-two tables, two heaters, doors, and windows. Click Try the demo wedding and five parallel runs return three valid plans with zero rules broken — plus English and Hindi.

### Scene 3 — Rules Held / Why Here (`0:21.4–0:34.8`, 13.40s)

Search Chacha to open Why here? See the exact feud arc separating both uncles, all fourteen elders warm, and six wheelchair guests on the central accessible aisle.

### Scene 4 — Before / After Compare (`0:34.8–0:46.9`, 12.08s)

Compare against naive list-order seating: simple seating breaks sixteen hard rules and splits twenty-seven families. Our solver breaks zero and keeps all fourteen elders warm.

### Scene 5 — Heater-Off Conflict (`0:46.9–1:08.6`, 21.68s)

Turn both heaters off to stress-test reality. Instead of returning a broken chart, the solver explains the exact shortfall — fourteen elders need non-draughty seats and zero are available — then ranks four concrete fixes. One click restores the heaters and clears every rule break.

### Scene 6 — Late RSVP Ripple (`1:08.6–1:24.8`, 16.24s)

Lock printed cards, then add the late five-guest Kulkarni family. Preview who moves first. Repair keeps them together at warm table T28 by moving only four guests and zero locked cards.

### Scene 7 — AWS Panel & `#judge` (`1:24.8–1:52.8`, 27.96s)

Open How this runs on AWS to trace the ap-south-1 pipeline: Amplify, throttled HTTP API, pure-stdlib Python 3.12 Lambdas, Step Functions Express fanning out five parallel seeds, DynamoDB single-table storage, EventBridge warmer, and CloudWatch alarms — plus real stage timings and estimated cost. Then open the judge page to verify all six live proofs in one click.

### Scene 8 — Close (`1:52.8–2:04.6`, 11.84s)

Over ninety automated tests, exact rule parity, and zero serious accessibility issues. Try Shaadi Seating Solver at `<AMPLIFY_URL_AFTER_DEPLOY>` — keeping every family warm.
