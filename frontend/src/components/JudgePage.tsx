import { useState } from "react";
import {
  ArrowLeft,
  CheckCircle2,
  Circle,
  Loader2,
  Play,
  Sparkles,
  AlertTriangle,
} from "lucide-react";
import type { EventResponse, Flavor, PlanResult, RippleDiff, ConflictReport } from "../types";
import { evaluateViolations, isElderGuest } from "../utils/ruleCheck";

export type ProofId =
  | "zero_rules"
  | "uncles_apart"
  | "elders_warm"
  | "wheelchairs"
  | "late_rsvp"
  | "conflict";

export interface ProofState {
  status: "idle" | "running" | "pass" | "fail";
  metric: string;
}

export interface JudgePageProps {
  lang: "en" | "hi";
  eventData: EventResponse | null;
  activePlan: PlanResult | null;
  plans: Partial<Record<Flavor, PlanResult>>;
  conflict: ConflictReport | null;
  isOfflineSample: boolean;
  onRunBaselineSolve: () => Promise<{ event: EventResponse; plan: PlanResult; elapsedSec: number } | null>;
  onRunLateRsvpProof: () => Promise<{ diff: RippleDiff | null; hv: number; elapsedSec: number } | null>;
  onRunConflictProof: () => Promise<{ conflict: ConflictReport | null; elapsedSec: number } | null>;
  onInspectGuest: (guestId: string) => void;
  onBackToHall: () => void;
}

function makeInitialStates(): Record<ProofId, ProofState> {
  return {
    zero_rules: { status: "idle", metric: "" },
    uncles_apart: { status: "idle", metric: "" },
    elders_warm: { status: "idle", metric: "" },
    wheelchairs: { status: "idle", metric: "" },
    late_rsvp: { status: "idle", metric: "" },
    conflict: { status: "idle", metric: "" },
  };
}

export function JudgePage({
  lang,
  eventData,
  activePlan,
  isOfflineSample,
  onRunBaselineSolve,
  onRunLateRsvpProof,
  onRunConflictProof,
  onInspectGuest,
  onBackToHall,
}: JudgePageProps) {
  const isHi = lang === "hi";
  const [proofs, setProofs] = useState<Record<ProofId, ProofState>>(makeInitialStates);
  const [runningAll, setRunningAll] = useState(false);

  const setProof = (id: ProofId, next: ProofState) => {
    setProofs((prev) => ({ ...prev, [id]: next }));
  };

  const evaluateSolvedProof = (
    id: "zero_rules" | "uncles_apart" | "elders_warm" | "wheelchairs",
    ev: EventResponse,
    plan: PlanResult,
    elapsedSec?: number,
  ) => {
    const tableById = new Map(ev.tables.map((t) => [t.id, t]));
    const violations = evaluateViolations(ev.guests, ev.tables, plan.assignment, undefined, undefined, "en");

    if (id === "zero_rules") {
      const hv = plan.hard_violations;
      const ms = typeof elapsedSec === "number" ? ` · ${elapsedSec.toFixed(2)}s` : "";
      setProof(id, {
        status: hv === 0 ? "pass" : "fail",
        metric: `${hv} hard violations · ${ev.guests.length} guests seated${ms}`,
      });
      return;
    }

    if (id === "uncles_apart") {
      const feudViol = violations.filter((v) => v.kind === "feud").length;
      const feudPairs = new Set<string>();
      for (const g of ev.guests) {
        for (const other of g.feud_ids ?? []) {
          const key = g.id < other ? `${g.id}:${other}` : `${other}:${g.id}`;
          feudPairs.add(key);
        }
      }
      setProof(id, {
        status: feudViol === 0 ? "pass" : "fail",
        metric: `${feudPairs.size - feudViol}/${feudPairs.size} rival pairs separated · ${feudViol} clashes`,
      });
      return;
    }

    if (id === "elders_warm") {
      const elders = ev.guests.filter((g) => isElderGuest(g));
      let warm = 0;
      let draughty = 0;
      for (const e of elders) {
        const z = tableById.get(plan.assignment[e.id])?.zone;
        if (z === "warm") warm += 1;
        else if (z === "draughty") draughty += 1;
      }
      setProof(id, {
        status: draughty === 0 ? "pass" : "fail",
        metric: `${warm}/${elders.length} warm · ${draughty} draughty`,
      });
      return;
    }

    const wcs = ev.guests.filter((g) => g.wheelchair);
    const wcViol = violations.filter(
      (v) => v.kind === "wheelchair_inaccessible" || v.kind === "wheelchair_over_limit",
    ).length;
    const wcOk = wcs.filter((g) => tableById.get(plan.assignment[g.id])?.accessible).length;
    setProof(id, {
      status: wcViol === 0 && wcOk === wcs.length ? "pass" : "fail",
      metric: `${wcOk}/${wcs.length} wheelchair guests at accessible aisle · ${wcViol} violations`,
    });
  };

  const runProof = async (id: ProofId) => {
    setProof(id, { status: "running", metric: isHi ? "चल रहा है…" : "Running…" });

    if (id === "late_rsvp") {
      const res = await onRunLateRsvpProof();
      if (!res || !res.diff) {
        setProof(id, { status: "fail", metric: isHi ? "रिपेयर चला नहीं" : "Repair unavailable" });
        return;
      }
      const pass = res.hv === 0 && res.diff.frozen_moved_count === 0;
      setProof(id, {
        status: pass ? "pass" : "fail",
        metric: `+${res.diff.added_guests.length} added · ${res.diff.moved_count} moved · ${res.diff.frozen_moved_count} frozen moved · ${res.elapsedSec.toFixed(2)}s`,
      });
      return;
    }

    if (id === "conflict") {
      const res = await onRunConflictProof();
      if (!res || !res.conflict) {
        setProof(id, { status: "fail", metric: isHi ? "कॉन्फ़्लिक्ट जाँच विफल" : "Conflict check unavailable" });
        return;
      }
      const fixes = res.conflict.fixes.length;
      setProof(id, {
        status: !res.conflict.feasible && fixes >= 1 ? "pass" : "fail",
        metric: `${res.conflict.hard_violations} conflicts found · ${fixes} ranked fixes · ${res.elapsedSec.toFixed(2)}s`,
      });
      return;
    }

    if (eventData && activePlan && eventData.scenario === "baseline") {
      evaluateSolvedProof(id, eventData, activePlan);
      return;
    }

    const solved = await onRunBaselineSolve();
    if (!solved) {
      setProof(id, { status: "fail", metric: isHi ? "सॉल्व उपलब्ध नहीं" : "Solve unavailable" });
      return;
    }
    evaluateSolvedProof(id, solved.event, solved.plan, solved.elapsedSec);
  };

  const runAll = async () => {
    if (runningAll) return;
    setRunningAll(true);
    try {
      const solved = await onRunBaselineSolve();
      if (solved) {
        evaluateSolvedProof("zero_rules", solved.event, solved.plan, solved.elapsedSec);
        evaluateSolvedProof("uncles_apart", solved.event, solved.plan, solved.elapsedSec);
        evaluateSolvedProof("elders_warm", solved.event, solved.plan, solved.elapsedSec);
        evaluateSolvedProof("wheelchairs", solved.event, solved.plan, solved.elapsedSec);
      } else {
        (["zero_rules", "uncles_apart", "elders_warm", "wheelchairs"] as const).forEach((k) =>
          setProof(k, { status: "fail", metric: "API / sample unavailable" }),
        );
      }
      await runProof("late_rsvp");
      await runProof("conflict");
    } finally {
      setRunningAll(false);
    }
  };

  const items: Array<{ id: ProofId; title: string; desc: string; inspectLabel?: string }> = [
    {
      id: "zero_rules",
      title: isHi ? "1. शून्य नियम उल्लंघन" : "1. Zero rules broken",
      desc: isHi ? "400-मेहमान बेसलाइन हॉल को हल करें।" : "Solve the full winter-wedding baseline hall and verify hv = 0.",
    },
    {
      id: "uncles_apart",
      title: isHi ? "2. नाराज़ चाचा अलग" : "2. Feuding uncles apart",
      desc: isHi ? "सभी अनबन वाले जोड़ों की अलग मेज़ जांचें।" : "Confirm every rival guest pair sits at separate tables.",
      inspectLabel: isHi ? "चाचा देखें" : "Inspect rival",
    },
    {
      id: "elders_warm",
      title: isHi ? "3. बुज़ुर्ग गर्म मेज़ पर" : "3. Elders seated warm",
      desc: isHi ? "कोई भी बुज़ुर्ग हवादार दरवाज़े के पास न हो।" : "Verify zero elders sit at draughty doorway tables.",
    },
    {
      id: "wheelchairs",
      title: isHi ? "4. व्हीलचेयर सुगम" : "4. Wheelchairs accessible",
      desc: isHi ? "हर व्हीलचेयर मेहमान गलियारे वाली सुगम मेज़ पर।" : "Confirm every wheelchair guest has an accessible aisle seat (max 2/table).",
    },
    {
      id: "late_rsvp",
      title: isHi ? "5. देर से आए RSVP का कम असर" : "5. Late RSVP minimal ripple",
      desc: isHi ? "5 नए मेहमान जोड़ें और लॉक सीटें स्थिर रखें।" : "Repair with the 5-guest late family while keeping locked cards untouched.",
    },
    {
      id: "conflict",
      title: isHi ? "6. कॉन्फ़्लिक्ट एक्सप्लेनर" : "6. Conflict explainer",
      desc: isHi ? "हीटर बंद होने पर समस्या और सुझाव जांचें।" : "Trigger Heater Off to verify exact deficit diagnosis and ranked fixes.",
    },
  ];

  const passCount = Object.values(proofs).filter((p) => p.status === "pass").length;

  return (
    <section
      className="surface-card win-panel judge-page fade-in"
      aria-label={isHi ? "जजों के लिए 60 सेकंड में जाँच" : "Judge verification checklist"}
    >
      <div className="win-panel-head">
        <div>
          <span className="win-eyebrow">
            {isOfflineSample ? "Offline sample · read-only proofs" : "Judge Verification · #judge"}
          </span>
          <h2 className="win-panel-title" style={{ fontSize: "1.45rem" }}>
            {isHi ? "60 सेकंड में 6 लाइव प्रमाण जाँचें" : "Verify 6 live proofs in 60 seconds"}
          </h2>
          <p className="win-panel-sub">
            {isOfflineSample
              ? "API is offline — proofs run against the real pre-computed solver bundle (not live)."
              : "Every button executes the real solver or checks real active seating assignments with measured numbers."}
          </p>
        </div>
        <div className="action-group">
          <button type="button" className="btn btn-primary" disabled={runningAll} onClick={() => void runAll()}>
            {runningAll ? <Loader2 size={14} className="spinner" aria-hidden="true" /> : <Sparkles size={14} aria-hidden="true" />}
            {runningAll ? "Running…" : "Run all 6 proofs"}
          </button>
          <button type="button" className="btn btn-secondary" onClick={onBackToHall}>
            <ArrowLeft size={14} aria-hidden="true" />
            {isHi ? "सीटिंग हॉल" : "Back to Seating Hall"}
          </button>
        </div>
      </div>

      <div className="judge-progress-strip">
        <span className={`pill ${passCount === 6 ? "pill-sage" : "pill-marigold"} tabular`}>
          {passCount}/6 passed
        </span>
        <span className="aws-muted">
          {isHi ? "किसी भी पंक्ति का 'Run it' दबाकर अलग से जाँचें।" : "Click 'Run it' on any check to verify independently."}
        </span>
      </div>

      <div className="judge-grid">
        {items.map((item) => {
          const st = proofs[item.id];
          return (
            <article key={item.id} className={`judge-card judge-card--${st.status}`}>
              <div className="judge-card-top">
                <div className="judge-status-title">
                  {st.status === "pass" ? (
                    <CheckCircle2 size={18} color="#1E523F" aria-hidden="true" />
                  ) : st.status === "fail" ? (
                    <AlertTriangle size={18} color="#5C1A2A" aria-hidden="true" />
                  ) : st.status === "running" ? (
                    <Loader2 size={18} className="spinner" color="#5C1A2A" aria-hidden="true" />
                  ) : (
                    <Circle size={18} color="#8D7B68" aria-hidden="true" />
                  )}
                  <h3>{item.title}</h3>
                </div>
                <button
                  type="button"
                  className="btn btn-secondary judge-run-btn"
                  disabled={st.status === "running" || runningAll}
                  onClick={() => void runProof(item.id)}
                >
                  <Play size={12} aria-hidden="true" />
                  Run it
                </button>
              </div>
              <p className="judge-desc">{item.desc}</p>
              {st.metric && <div className="judge-metric tabular">{st.metric}</div>}
              {item.inspectLabel && eventData && (
                <button
                  type="button"
                  className="util-btn"
                  style={{ width: "fit-content", marginTop: 4 }}
                  onClick={() => {
                    const rival = eventData.guests.find((g) => (g.feud_ids?.length ?? 0) > 0);
                    if (rival) {
                      onInspectGuest(rival.id);
                      onBackToHall();
                    }
                  }}
                >
                  {item.inspectLabel}
                </button>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}
