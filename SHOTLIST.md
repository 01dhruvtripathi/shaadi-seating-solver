# Manual Recording Shotlist — 1920×1080 (`2:05.36` synced script + `~20s` SFN clip)

Companion click-by-click guide to [`VOICEOVER.md`](VOICEOVER.md) so a human can record cleanly in OBS, Loom, or Game Bar at **1920×1080, 30 fps**.

## Pre-Flight Setup
- Open Chrome/Edge at **1920×1080**, **100% zoom**, bookmarks bar hidden (`Ctrl+Shift+B`), Do Not Disturb **ON**.
- Tab 1: Live Amplify URL (`https://main.d2q3i7xzaymsbe.amplifyapp.com`) — or local fallback (`http://127.0.0.1:4173/`) + `local_api.py --port 8787`. *(If recording offline sample, keep the amber `"Offline sample, not live"` banner visible so the demo stays honest.)*
- Tab 2 (optional for Scene 7): AWS Console → Step Functions → `SeatingStateMachine-JuGQzEo8Ldy6` graph (`ap-south-1`).
- Tab 3 (optional for Scene 7): CloudWatch Logs `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow`.
- Confirm zero credentials, emails, tokens, or personal data appear on screen.

---

## Scene-by-Scene Click Path

### Scene 1 — Hook (`0:00.0–0:08.6`, 8.60s)
1. Start on Tab 1 (`Baseline · 2 Heaters`), **EN** active, clean top-of-page framing showing hero header, AWS badges (`Amplify · Step Functions · Lambda`), and floor plan overview.
2. Slowly hover mouse once over: patio heaters (`H1`, `H2`), central accessible aisle, entrance doors (`D1`, `D2`), and Reserve tables (`T41`, `T42`).
3. Do not click yet.

### Scene 2 — Load & Solve (`0:08.6–0:21.6`, 13.04s)
1. Click **`Try the demo wedding`** (primary CTA).
2. Hold 2 seconds on the Summary Card (`All 400 guests seated`, `0 rules broken`), warmth heatmap, and 3 flavor tabs.
3. Click **`Family-together`**, pause 1.5s; click **`Fewest-changes`**, pause 1.5s; click back to **`Comfort-first`**.
4. Click **`हिंदी`** toggle, hold 2s so viewers see translated labels with English guest names unchanged, then click **`EN`**.

### Scene 3 — Rules Held / Why Here (`0:21.6–0:34.6`, 13.00s)
1. Press **`/`** to focus guest search, type `Chacha`, press `Enter` / click `Ramesh Sharma (Chacha)`.
2. Hold 3s on **`Why here?`** panel and the dashed maroon feud arc separating `Ramesh Sharma` and `Suresh Verma`.
3. Click **`Warm-zone elder`** (or an elder row) for 2s, then **`Wheelchair aisle seat`** (or a wheelchair guest) for 2s to show `14/14` elders warm and `6/6` wheelchairs at accessible aisle tables.

### Scene 4 — Before / After Compare (`0:34.6–0:46.5`, 11.84s)
1. Click **`Compare with simple seating`** toggle button.
2. Hold steady on the grouped SVG bar chart and side-by-side table showing:
   - Simple: `16` rules broken, `7` elders draughty, `27` families split, `6` WC misplaced, `3` feuds, `2` elders warm.
   - Solver: `0` rules broken, `0` elders draughty, `5` families split, `0` WC misplaced, `0` feuds, `14` elders warm.
3. Close the compare panel.

### Scene 5 — Heater-Off Conflict (`0:46.5–1:04.6`, 18.16s)
1. Switch scenario pill to **`Heater Off · Infeasible`** (or **`Heater Off`**) and click **`Solve Seating`**.
2. Hold 4s on the **Conflict** panel (`14` elders need non-draughty seats, `0` available, deficit `14`, `4` ranked fixes).
3. Scroll slightly if needed so **`Apply Fix: Turn Heaters On`** (top fix) is clearly readable.
4. Click **`Apply Fix`** and hold 2s as the hall recovers to **`0` rules broken**.

### Scene 6 — Late RSVP Ripple (`1:04.6–1:23.8`, 19.12s)
1. Click a seated guest on the floor plan → click **`Freeze / Printed Card`** (confirm lock badge).
2. Click **`+ Late RSVP`** → keep **`Freeze current elders before repairing?`** checked → click **`Quick Demo Family of 5`** (Kulkarni family).
3. Click **`Preview who moves`** (hold 1.5s), then submit repair.
4. Hold 3s on **Ripple Diff**: **`+5 Added`**, **`4 Moved`**, **`0 Frozen Moved`**, warm table **`T28`**.
5. Click **`Place cards`** to flash **`Table Place Cards (42 tables)`** modal for 2s (mention **`Copy summary (WhatsApp)`**), then press **`Esc`** to close.

### Scene 7 — AWS Panel & Step Functions (`1:23.8–1:52.0`, 28.28s)
1. Click **`How this runs on AWS`** toggle button.
2. Point briefly across the lit inline SVG flow (`Amplify → API Gateway → Lambda → Step Functions → DynamoDB`), measured stage timing bars, execution ARN text, and **`Per-solve cost (estimate)`** formula table.
3. *(Optional if deployed live):* switch to Tab 2 (**Step Functions** `SeatingStateMachine` graph) for 3s, then Tab 3 (**CloudWatch Logs** `request_id` line) for 3s.

### Scene 8 — Close (`1:52.0–2:05.4`, 13.32s)
1. Switch back to Tab 1 showing the solved floor plan (`0` rules broken, warm glow) — or open `#judge` with `6/6 passed` visible.
2. Overlay / show final URL card: **`https://main.d2q3i7xzaymsbe.amplifyapp.com`** + `https://github.com/01dhruvtripathi/shaadi-seating-solver`. Hold 3s and stop recording.

---

## Post-Record Checks
- Runtime is **≤ 3:00** (target **~2:25** with the 20s AWS Step Functions console clip).
- Audio peaks clean, no mic pops or background notifications.
- Export 1080p MP4 (H.264) or WebM, upload as **Public** or **Unlisted**, and test opening in an incognito window before pasting into the Winter Hacks form.
