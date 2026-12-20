# Own-Voice Recording Script — Shaadi Seating Solver (v2)

Timed directly to [`silent_master_v2.mp4`](silent_master_v2.mp4) (**`02:53.90`** / `173.90s`, `1920x1080`, `30 fps`, silent).
Record your voice in a quiet room, then run:
```bash
python video/v2/own_voice/mux_own_voice.py path/to/my_voice.wav --output video/v2/final_submission_own_voice.mp4
```

| ID | Scene | Start | End | Dur (s) | Words | Spoken Line |
| --- | --- | --- | --- | ---: | ---: | --- |
| `s001` | 01_hook | `00:00.15` | `00:05.04` | 4.89 | 13 | Seating 400 guests at a winter wedding is tough on every host family. |
| `s002` |  | `00:05.43` | `00:13.68` | 8.25 | 16 | Grandparents need warmth away from doors. Wheelchairs need wide aisles. Two uncles cannot share a table. |
| `s003` |  | `00:13.88` | `00:18.42` | 4.54 | 11 | Then a family sends a late RSVP after cards are printed. |
| `s004` | 02_load_solve | `00:19.00` | `00:24.74` | 5.74 | 13 | Shaadi Seating Solver models 42 tables, 2 heaters, 2 doors, and 3 windows. |
| `s005` |  | `00:24.94` | `00:30.49` | 5.55 | 10 | One click runs a deterministic simulated annealing optimizer on AWS. |
| `s006` |  | `00:30.69` | `00:35.89` | 5.20 | 13 | During this real wait, five parallel layouts compete to obey every hard rule. |
| `s007` |  | `00:36.09` | `00:41.83` | 5.74 | 11 | Zero rules broken. Comfort-first puts all 14 elders in warm seats. |
| `s008` |  | `00:42.03` | `00:45.79` | 3.76 | 6 | Family-together splits zero of 110 families. |
| `s009` | 03_rules_held | `00:46.33` | `00:51.72` | 5.39 | 14 | Click any guest to ask Why here. This elder sits near the patio heater. |
| `s010` |  | `00:51.92` | `00:56.74` | 4.82 | 11 | Six wheelchair users get accessible aisle tables, reserving two seats each. |
| `s011` |  | `00:56.94` | `01:01.96` | 5.02 | 14 | Search Chacha to see both feuding uncles kept apart with a dashed feud line. |
| `s012` |  | `01:02.16` | `01:08.27` | 6.11 | 14 | Ramesh Sharma and Suresh Verma sit at separate tables, alongside four other rival pairs. |
| `s013` | 04_compare | `01:08.78` | `01:11.63` | 2.85 | 6 | Compare this against simple list-order seating. |
| `s014` |  | `01:11.83` | `01:16.71` | 4.88 | 10 | Simple seating breaks 16 hard rules and splits 27 families. |
| `s015` |  | `01:16.91` | `01:21.57` | 4.66 | 10 | Our optimizer breaks zero rules and keeps every grandparent warm. |
| `s016` | 05_heater_off | `01:22.15` | `01:25.20` | 3.05 | 9 | Now turn both heaters off to stress-test the hall. |
| `s017` |  | `01:25.40` | `01:32.38` | 6.98 | 16 | Instead of a broken chart, it explains the math: 14 elders need sheltered seats, 0 available. |
| `s018` |  | `01:32.58` | `01:39.13` | 6.55 | 13 | It ranks four concrete fixes. One click restores heaters and clears every violation. |
| `s019` | 06_late_rsvp | `01:39.73` | `01:44.14` | 4.41 | 9 | Next, lock a printed card; elders stay auto-locked too. |
| `s020` |  | `01:44.34` | `01:49.63` | 5.29 | 10 | Add the late five-person Kulkarni family, including a 74-year-old elder. |
| `s021` |  | `01:49.83` | `01:52.77` | 2.94 | 8 | Preview who moves before saving a single change. |
| `s022` |  | `01:52.97` | `02:00.18` | 7.21 | 17 | Repair seats all five together at warm table T28, moving just 4 guests and 0 locked cards. |
| `s023` | 07a_aws_panel | `02:00.83` | `02:06.68` | 5.85 | 12 | Here is how every solve runs in AWS ap-south-1, deployed with SAM. |
| `s024` |  | `02:06.88` | `02:13.87` | 6.99 | 15 | Amplify Hosting serves the app through throttled API Gateway to pure Python 3.12 Lambda functions. |
| `s025` |  | `02:14.07` | `02:21.44` | 7.37 | 15 | DynamoDB stores plans, an EventBridge warmer runs every 5 minutes, and CloudWatch guards three alarms. |
| `s026` | 07b_sfn_replay | `02:22.88` | `02:27.27` | 4.39 | 10 | This Step Functions Express trace comes from real CloudWatch Logs. |
| `s027` |  | `02:27.47` | `02:34.21` | 6.74 | 14 | Validate checks rules, SolveMap fans out five parallel seeds, and PickBest chooses each flavor. |
| `s028` |  | `02:34.47` | `02:39.93` | 5.46 | 14 | The Choice state saves valid plans to DynamoDB or routes conflicts to the explainer. |
| `s029` | 08_close | `02:40.42` | `02:47.05` | 6.63 | 13 | Verified by 91 Python tests, 44 UI tests, and 0 serious accessibility issues. |
| `s030` |  | `02:47.27` | `02:53.24` | 5.97 | 15 | Try Shaadi Seating Solver live at the link on screen. Code is public on GitHub. |
