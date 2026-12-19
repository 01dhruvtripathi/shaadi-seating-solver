# Voiceover Script — Shaadi Seating Solver (2:50 / 170s)

8 crisp scenes timed to **170 seconds (`2:50`)** at a calm pace (~130–145 words/minute). Plain, direct words; zero filler.

| Scene | Time | Duration | Focus |
| ---: | --- | ---: | --- |
| 1 | `0:00–0:15` | 15s | Hook — winter wedding seating pain |
| 2 | `0:15–0:40` | 25s | Load + Solve 400 guests |
| 3 | `0:40–1:05` | 25s | Rules held & Why here? |
| 4 | `1:05–1:25` | 20s | Before / after compare |
| 5 | `1:25–1:50` | 25s | Heater-off conflict & fix |
| 6 | `1:50–2:15` | 25s | Late RSVP ripple & place cards |
| 7 | `2:15–2:40` | 25s | AWS panel & Step Functions |
| 8 | `2:40–2:50` | 10s | Close + live URL placeholder |
| **Total** | **`0:00–2:50`** | **`170s`** | |

---

### Scene 1 — Hook (`0:00–0:15`, 15s)

Winter Indian weddings make seating 400 guests stressful. Grandparents need warmth away from cold doors. Wheelchair users need wide aisle tables. Two feuding uncles cannot sit together. One late RSVP ruins printed cards. Meet Shaadi Seating Solver.

### Scene 2 — Load & Solve (`0:15–0:40`, 25s)

This demo pavilion holds 420 seats across 42 tables, including two Reserve tables, two patio heaters, doors, and windows. Click Try the demo wedding and five parallel runs return three valid layouts in under a second of compute: Comfort-first, Family-together, and Fewest-changes — all with zero rules broken. You can switch between English and Hindi while guest names stay untouched.

### Scene 3 — Rules Held / Why Here (`0:40–1:05`, 25s)

Every seat comes with a clear reason, with no AI guesswork. Search for Chacha to open Why here? and see the feud line keeping Ramesh Sharma apart from Suresh Verma. Quick checks show all 14 elders warm in Comfort-first and all six wheelchair guests seated at accessible central-aisle tables.

### Scene 4 — Before / After Compare (`1:05–1:25`, 20s)

Click Compare with simple seating to test naive list order on the same 400 guests. Simple seating breaks 16 hard rules: seven draughty elders, six wheelchair errors, three feud clashes, and 27 split families. Our solver breaks zero rules and keeps all 14 elders warm.

### Scene 5 — Heater-Off Conflict (`1:25–1:50`, 25s)

Now turn both heaters off to see what happens when reality changes. Instead of returning a broken chart, the solver explains the exact shortfall: 14 elders need non-draughty seats and zero are available. It ranks four concrete fixes. Click Apply Fix to turn heaters back on and return to zero violations.

### Scene 6 — Late RSVP Ripple (`1:50–2:15`, 25s)

Lock your printed cards, then add the late five-guest Kulkarni family, including a 74-year-old elder and two kids. Preview who moves first. The repair keeps the entire family together at warm table T28 by moving only four guests and zero locked cards. Then preview all 42 place cards or copy a WhatsApp summary.

### Scene 7 — AWS Panel & Step Functions (`2:15–2:40`, 25s)

Open How this runs on AWS to trace the serverless pipeline in ap-south-1: Amplify, throttled HTTP API, Python 3.12 Lambdas, Step Functions Express fanning out five parallel seeds, DynamoDB single-table storage, a five-minute warmer, and CloudWatch alarms. Even estimated per-solve cost is shown with the formula right beside measured stage timings.

### Scene 8 — Close (`2:40–2:50`, 10s)

Eighty-six passing tests, exact Python-to-browser rule parity, and zero serious accessibility issues. Try Shaadi Seating Solver at `<LIVE_AMPLIFY_URL>` — keeping every family warm and happily seated.
