# Voiceover Script — Shaadi Seating Solver v2 (`2:53.90`, Cue-Locked)

Synced verbatim to [`video/v2/final_submission_v2.mp4`](video/v2/final_submission_v2.mp4) (`173.90s`, `30 fps`, `en-IN-PrabhatNeural` `+8%` via `edge-tts 7.4.2`, `-16.00 LUFS`), [`video/v2/final_submission_v2.srt`](video/v2/final_submission_v2.srt) (`39` cues, `<= 41` chars/line, `<= 16.49` CPS), and [`video/v2/own_voice/script.md`](video/v2/own_voice/script.md). Total: **`362` caption words** (**`133.1 wpm`** active speech / **`124.9 wpm`** incl. pauses). Legacy v1 script preserved in git history (`v6-final`).

| Scene | Time | Dur | Words | Active WPM | Focus |
| --- | --- | ---: | ---: | ---: | --- |
| `01_hook` | `0:00.00–0:18.67` | `18.67s` | 40 | 135.7 | Hook & Who It Is For |
| `02_load_solve` | `0:18.67–0:46.00` | `27.33s` | 53 | 122.4 | Load Demo & Solve |
| `03_rules_held` | `0:46.00–1:08.50` | `22.50s` | 53 | 149.0 | Rules Held & Why Here |
| `04_compare` | `1:08.50–1:21.87` | `13.37s` | 26 | 125.9 | Compare With Simple Seating |
| `05_heater_off` | `1:21.87–1:39.40` | `17.53s` | 38 | 137.5 | Heater-Off Conflict & Fix |
| `06_late_rsvp` | `1:39.40–2:00.50` | `21.10s` | 44 | 133.0 | Late RSVP Minimal-Disruption Repair |
| `07a_aws_panel` | `2:00.50–2:21.73` | `21.23s` | 42 | 124.7 | Where AWS Fits (App Panel & Judge Page) |
| `07b_sfn_replay` | `2:21.73–2:40.27` | `18.53s` | 38 | 137.4 | Step Functions Express Trace Replay |
| `08_close` | `2:40.27–2:53.90` | `13.63s` | 28 | 133.3 | Close & Live Links |
| **Total** | **`0:00.00–2:53.90`** | **`173.90s`** | **362** | **133.1** | *All 30/30 cues locked `+0.05..+0.15s`* |

---

### 01_hook — Hook & Who It Is For (`0:00.00–0:18.67`, `18.67s`)

- **`s001` (`s1_title_visible`):** Seating 400 guests at a winter wedding is tough on every host family.
- **`s002` (`s1_hall_visible`):** Grandparents need warmth away from doors. Wheelchairs need wide aisles. Two uncles cannot share a table.
- **`s003` (`s1_door_hover`):** Then a family sends a late RSVP after cards are printed.

### 02_load_solve — Load Demo & Solve (`0:18.67–0:46.00`, `27.33s`)

- **`s004` (`s2_ready`):** Shaadi Seating Solver models 42 tables, 2 heaters, 2 doors, and 3 windows.
- **`s005` (`s2_click_demo`):** One click runs a deterministic simulated annealing optimizer on AWS.
- **`s006` (`s2_solve_started`):** During this real wait, five parallel layouts compete to obey every hard rule.
- **`s007` (`s2_plan_ready`):** Zero rules broken. Comfort-first puts all 14 elders in warm seats.
- **`s008` (`s2_click_family`):** Family-together splits zero of 110 families.

### 03_rules_held — Rules Held & Why Here (`0:46.00–1:08.50`, `22.50s`)

- **`s009` (`s3_elder_why`):** Click any guest to ask Why here. This elder sits near the patio heater.
- **`s010` (`s3_wc_why`):** Six wheelchair users get accessible aisle tables, reserving two seats each.
- **`s011` (`s3_chacha_why`):** Search Chacha to see both feuding uncles kept apart with a dashed feud line.
- **`s012` (`s3_mama_why`):** Ramesh Sharma and Suresh Verma sit at separate tables, alongside four other rival pairs.

### 04_compare — Compare With Simple Seating (`1:08.50–1:21.87`, `13.37s`)

- **`s013` (`s4_compare_open`):** Compare this against simple list-order seating.
- **`s014` (`s4_compare_hold`):** Simple seating breaks 16 hard rules and splits 27 families.
- **`s015` (`s4_compare_solver`):** Our optimizer breaks zero rules and keeps every grandparent warm.

### 05_heater_off — Heater-Off Conflict & Fix (`1:21.87–1:39.40`, `17.53s`)

- **`s016` (`s5_heater_off_click`):** Now turn both heaters off to stress-test the hall.
- **`s017` (`s5_conflict_open`):** Instead of a broken chart, it explains the math: 14 elders need sheltered seats, 0 available.
- **`s018` (`s5_fixes_hover`):** It ranks four concrete fixes. One click restores heaters and clears every violation.

### 06_late_rsvp — Late RSVP Minimal-Disruption Repair (`1:39.40–2:00.50`, `21.10s`)

- **`s019` (`s6_lock_card`):** Next, lock a printed card; elders stay auto-locked too.
- **`s020` (`s6_modal_open`):** Add the late five-person Kulkarni family, including a 74-year-old elder.
- **`s021` (`s6_preview_click`):** Preview who moves before saving a single change.
- **`s022` (`s6_ripple_visible`):** Repair seats all five together at warm table T28, moving just 4 guests and 0 locked cards.

### 07a_aws_panel — Where AWS Fits (App Panel & Judge Page) (`2:00.50–2:21.73`, `21.23s`)

- **`s023` (`s7_aws_open`):** Here is how every solve runs in AWS ap-south-1, deployed with SAM.
- **`s024` (`s7_aws_diagram`):** Amplify Hosting serves the app through throttled API Gateway to pure Python 3.12 Lambda functions.
- **`s025` (`s7_aws_timings`):** DynamoDB stores plans, an EventBridge warmer runs every 5 minutes, and CloudWatch guards three alarms.

### 07b_sfn_replay — Step Functions Express Trace Replay (`2:21.73–2:40.27`, `18.53s`)

- **`s026` (`s7_sfn_start`):** This Step Functions Express trace comes from real CloudWatch Logs.
- **`s027` (`s7_sfn_map`):** Validate checks rules, SolveMap fans out five parallel seeds, and PickBest chooses each flavor.
- **`s028` (`s7_sfn_branch`):** The Choice state saves valid plans to DynamoDB or routes conflicts to the explainer.

### 08_close — Close & Live Links (`2:40.27–2:53.90`, `13.63s`)

- **`s029` (`s8_close_visible`):** Verified by 91 Python tests, 44 UI tests, and 0 serious accessibility issues.
- **`s030` (`s8_url_highlight`):** Try Shaadi Seating Solver live at the link on screen. Code is public on GitHub.
