# Video v2 Storyboard — Shaadi Seating Solver

**Target duration:** `~160–168s` (`2:40–2:48`, strictly `< 175s` and `< 3:00`)  
**Target narration:** `~360` spoken words (`130–150 wpm`, every scene within `120–155 wpm`)  
**Audience:** Winter Hacks (WeMakeDevs × AWS Builder Center) judges — video-only evaluation.  
**Tone:** Simple spoken English, short sentences, zero filler, zero hype, zero claim of "AI" (it is a **simulated annealing optimizer**).

---

## Verified Source-of-Truth Numbers (Cited)

| Claim in Narration | Exact Value | Source |
|---|---|---|
| Hall guests / families / tables / seats | `400` guests, `110` families, `42` tables (`40` main + `2` Reserve), `420` seats | `data/demo_baseline.json`, `README.md:137` |
| Heaters / doors / windows | `2` heaters (`H1`, `H2`), `2` doors, `3` windows | `data/demo_baseline.json` |
| Warm zone tables / seats | `4` warm tables (`T15`, `T21`, `T22`, `T28`), `40` warm seats | `offline_sample.json` |
| Elders / wheelchairs / minors / feuds | `14` elders (`71–86`), `6` wheelchair users (2 seats each, max 2/table), `25` minors, `5` feud pairs | `data/demo_baseline.json` |
| Feuding uncles | `G001` Ramesh Sharma (`Chacha`) & `G003` Suresh Verma (`Mama`) | `data/demo_baseline.json` |
| Comfort-first flavor | `14/14` elders warm, `0` draughty, `0` rules broken, `5` split families | `offline_sample.json` |
| Family-together flavor | `0/110` split families, `10/14` elders warm, `0` rules broken | `offline_sample.json` |
| Naive list-order baseline | `16` broken hard rules (`7` draughty elders, `6` wheelchair errors, `3` feud clashes), `27` split families | `offline_sample.json.naive_baseline` |
| Heater-off conflict | `14` elders need sheltered seats, `0` available (deficit `14`), `4` ranked fixes | `offline_sample.json.heater_off_conflict` |
| Late RSVP (`F_LATE_DEMO`) | `5` Kulkarni guests (incl. Pooja, age `74`), `4` moved, `0` locked cards moved, warm table `T28` | `BUGHUNT_REPORT.md:19`, live UI `#165` (`14` auto-frozen elders + any manual lock) |
| Live AWS stack (`ap-south-1`) | `UPDATE_COMPLETE`, `30` resources, Amplify Job `3`, `10 req/s` / `20` burst, `5` parallel `1769 MB` Lambda seeds, DynamoDB `PAY_PER_REQUEST`, EventBridge `5-min` warmer, CloudWatch `3/3 OK`, `SAM` | `backend/template.yaml`, `LIVE_REPORT.md`, `BUGHUNT_REPORT.md` |
| Live timings | Cold `6.35s`, warm `2.39–3.59s`, 5-seed parallel UI `2.91s` (`SolveWorker` `~0.48s`) | `PERF_LOG.md` |
| Automated quality | `91/91` pytest (`91%` cov), `44/44` Vitest, `1,000/1,000` rule parity, `31/31` live axe (`0` crit/ser/mod), Lighthouse `100` Desktop / `100` A11y | `BUGHUNT_REPORT.md` |

---

## TTS Pronunciation Map (Speech Only — Never in Captions)

| Display Text (Captions) | TTS Respelling (Audio Only) | Note |
|---|---|---|
| `Shaadi` | `Shaadi` *(test vs `Shah-dee`)* | Audition both voices! |
| `Nani` | `Naa-nee` | Soft dental `a` |
| `Haldi` | `Hal-dee` | Clear two syllables |
| `Mehendi` | `Meh-hen-dee` | Avoid `mee-hendi` |
| `Sangeet` | `Sun-geet` | Avoid `san-jit` |
| `Baraat` | `Buh-raat` | Avoid `bar-at` |
| `Hindi` | `Hin-dee` | Clear ending |
| `Kulkarni` | `Kool-kar-nee` | Fixes v1 dropped `r` (`"kulkani"`) |
| `Chacha` | `Chaa-chaa` | Clear Hindi uncle term |
| `Mama` | `Maa-maa` | Distinguish from English "mama" |
| `non-draughty` | `non-drafty` *(or `sheltered`)* | Fixes v1 `"non roti"`!! |
| `draughty` | `drafty` | Avoid UK spelling TTS glitch |
| `AWS` | `A W S` | Distinct letters |
| `DynamoDB` | `Dynamo D B` | Distinct letters |
| `EventBridge` | `Event Bridge` | Slight word separation |
| `Amplify` | `Amplify` | Standard |
| `SAM` | `AWS Sam` / `Sam` | Clear acronym |
| `ARN` | `A R N` | Distinct letters |
| `RSVP` / `RSVPs` | `R S V P` / `R S V Ps` | Fixes v1 `"Leita SVPS"`!! |
| `Python 3.12` | `Python three point twelve` | Fixes v1 `"3.1 to"`!! |
| `SolveMap` | `Solve Map` | Fixes v1 `"solve math"`!! |
| `PickBest` | `Pick Best` | Two clean words |
| `T28` | `table T twenty-eight` | Natural spoken table id |
| `ap-south-1` | `A P south one` | Clear AWS region |
| `Wi-Fi` / `CSV` | `C S V` | Distinct letters |

---

## 8-Scene Cue-Locked Script (`video/v2/timeline.json`)

Every sentence has a named UI cue and max allowed start offset `[-0.3, +0.5]s`:

1. **Scene 1 — Hook & Who It Is For (~14 s, 32 words)**
   - Title opener (`2.5s`, crisp maroon/gold card, zero black frame) → smooth crossfade into live baseline pavilion floor plan showing heaters, cold doors, windows, accessible aisle.
   - `s001` (`cue: s1_title_visible`): *"Seating four hundred guests at a winter wedding is tough on every host family."*
   - `s002` (`cue: s1_hall_visible`): *"Grandparents need warmth away from doors. Wheelchairs need wide aisles. Two uncles cannot share a table."*
   - `s003` (`cue: s1_door_hover`): *"Then a family sends a late RSVP after cards are printed."*

2. **Scene 2 — Load Demo & Solve (~26 s, 54 words)**
   - Starts right on ready Welcome ribbon → cursor moves & clicks `Try the demo wedding` → narrates during the **real un-cut solve wait** → `0 Hard Violations` summary card → switches to `Family-together`, then back to `Comfort-first` (+ quick 2.5s `Hindi` toggle if smooth!).
   - `s004` (`cue: s2_ready`): *"Shaadi Seating Solver handles forty-two tables, two heaters, two doors, and three windows."*
   - `s005` (`cue: s2_click_demo`): *"One click runs a deterministic simulated annealing optimizer on AWS."*
   - `s006` (`cue: s2_solve_started`): *"During this real wait, five parallel layouts compete to obey every hard rule."*
   - `s007` (`cue: s2_plan_ready`): *"Zero rules broken. Comfort-first puts all fourteen elders in warm seats."*
   - `s008` (`cue: s2_click_family`): *"Family-together splits zero of one hundred ten families."*

3. **Scene 3 — Rules Held & Why Here (~26 s, 55 words)**
   - Search & click elder `G072` → cursor highlights `Why here?` warm zone → click wheelchair guest `G120` → highlight accessible aisle table `T21` → search `Chacha`, click `G001` (Ramesh Sharma) → highlight feud arc & `G003` (Suresh Verma).
   - `s009` (`cue: s3_elder_why`): *"Click any guest to ask Why here. This elder sits near the patio heater."*
   - `s010` (`cue: s3_wc_why`): *"Six wheelchair users get accessible aisle tables, reserving two seats each."*
   - `s011` (`cue: s3_chacha_why`): *"Search Chacha to see both feuding uncles kept apart with a dashed feud line."*
   - `s012` (`cue: s3_mama_why`): *"Ramesh Sharma and Suresh Verma sit at separate tables, alongside four other rival pairs."*

4. **Scene 4 — Compare With Simple Seating (~14 s, 30 words)**
   - Click `Compare with simple seating` → hold bar chart & table cleanly → close.
   - `s013` (`cue: s4_compare_open`): *"Compare this against simple list-order seating."*
   - `s014` (`cue: s4_compare_hold`): *"Simple seating breaks sixteen hard rules and splits twenty-seven families."*
   - `s015` (`cue: s4_compare_solver`): *"Our optimizer breaks zero rules and keeps every grandparent warm."*

5. **Scene 5 — Heater-Off Conflict & Auto-Fix (~18 s, 40 words)**
   - Click `Heater Off · Infeasible` → click `Solve Seating` → ConflictPanel renders (`14` needed, `0` available, `4` fixes) → cursor hovers fixes → click `Apply Fix: Turn Heaters On` → recovers to `0 Hard Violations`.
   - `s016` (`cue: s5_heater_off_click`): *"Now turn both heaters off to stress-test the hall."*
   - `s017` (`cue: s5_conflict_open`): *"Instead of a broken chart, it explains the math: fourteen elders need sheltered seats, zero available."*
   - `s018` (`cue: s5_fixes_hover`): *"It ranks four concrete fixes. One click restores heaters and clears every violation."*

6. **Scene 6 — Late RSVP Minimal-Disruption Repair (~26 s, 53 words)**
   - Lock 1 printed card manually (note auto-freeze elders keeps `14` elders locked too!) → click `+ Late RSVP` → click `Use Demo Family of 5` → click `Preview who moves` → hold preview → click `Seat 5 Guests & Repair` → `RippleDiffPanel` (`+5`, `4` moved, `0` frozen moved, `T28`).
   - `s019` (`cue: s6_lock_card`): *"Next, lock a printed card; elders stay auto-locked too."*
   - `s020` (`cue: s6_modal_open`): *"Add the late five-guest Kulkarni family, including a seventy-four-year-old elder."*
   - `s021` (`cue: s6_preview_click`): *"Preview who moves before saving a single change."*
   - `s022` (`cue: s6_ripple_visible`): *"Repair seats all five together at warm table T28, moving just four guests and zero locked cards."*

7. **Scene 7 — Where AWS Fits (`7a` App Panel + `7b` SFN Replay, ~36 s, 77 words)**
   - **`7a` (~18 s):** Click `How this runs on AWS` → hold inline SVG + real timings + execution ID + estimate cost → brief scroll/open `#judge` (`6/6 passed`, `4s` clean view — NOT 13.7s freeze!).
   - `s023` (`cue: s7_aws_open`): *"Here is how every solve runs in AWS ap-south-1, deployed with SAM."*
   - `s024` (`cue: s7_aws_diagram`): *"Amplify Hosting serves the app through throttled API Gateway to pure Python 3.12 Lambdas."*
   - `s025` (`cue: s7_aws_timings`): *"DynamoDB stores plans, an EventBridge warmer runs every five minutes, and CloudWatch guards three alarms."*
   - **`7b` (~18 s):** Smooth 0.25s cut into crisp `video/sfn_workflow_20s.mp4` (converted to 30 fps, clean `****3818` redacted trace!).
   - `s026` (`cue: s7_sfn_start`): *"This Step Functions Express trace comes from real CloudWatch Logs."*
   - `s027` (`cue: s7_sfn_map`): *"Validate checks rules, SolveMap fans out five parallel seeds, and PickBest chooses each flavor."*
   - `s028` (`cue: s7_sfn_branch`): *"The Choice state saves valid plans to DynamoDB or routes conflicts to the explainer."*

8. **Scene 8 — Close (~12 s, 22 words)**
   - Crisp closing slate (no stale badges! Displays verified `v6-final`: `91/91` pytest, `44/44` Vitest, `31/31` live axe, Lighthouse `100` Desktop / `100` A11y, live URL `https://main.d2q3i7xzaymsbe.amplifyapp.com`, GitHub `github.com/01dhruvtripathi/shaadi-seating-solver`).
   - `s029` (`cue: s8_close_visible`): *"Verified by ninety-one Python tests, forty-four UI tests, and zero serious accessibility issues."*
   - `s030` (`cue: s8_url_highlight`): *"Try Shaadi Seating Solver live at the link on screen. Code is public on GitHub."*

*(Total = **30 sentences, ~363 spoken words** across `~164s` → **`~133 wpm` overall**, zero scene `< 110` or `> 155 wpm`! Zero URL read aloud verbatim — caption & spoken text match accurately!)*
