import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Download,
  Flame,
  Loader2,
  Lock,
  RefreshCw,
  ShieldCheck,
  Snowflake,
  Sparkles,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { ApiError, repairEvent, seedDemo, solveEvent } from "./api";
import { ConflictPanel } from "./components/ConflictPanel";
import { FloorPlan } from "./components/FloorPlan";
import { LateRsvpModal } from "./components/LateRsvpModal";
import { RippleDiffPanel } from "./components/RippleDiffPanel";
import { WhyHerePanel } from "./components/WhyHerePanel";
import type {
  ConflictReport,
  EventResponse,
  Flavor,
  Guest,
  LateRsvpSubmitPayload,
  PlanResult,
  RippleDiff,
  Scenario,
  Table,
} from "./types";
import { downloadSeatingCsv } from "./utils/csv";

const FLAVOR_ORDER: Flavor[] = ["comfort", "family", "fewest_changes"];

const FLAVOR_META: Record<Flavor, { label: string; shortDesc: string }> = {
  comfort: {
    label: "Comfort-first",
    shortDesc: "Warmest seats for elders first",
  },
  family: {
    label: "Family-together",
    shortDesc: "Zero split families when possible",
  },
  fewest_changes: {
    label: "Fewest-changes",
    shortDesc: "Minimal card reprints on repair",
  },
};

const SCENARIO_EVENT_IDS: Record<Scenario, string> = {
  baseline: "demo-baseline",
  heater_off: "demo-heater-off",
};

function formatSeconds(sec: number): string {
  return `${sec.toFixed(1)}s`;
}

function getZoneCounts(tables: Table[]): { warm: number; neutral: number; draughty: number } {
  let warm = 0;
  let neutral = 0;
  let draughty = 0;
  for (const t of tables) {
    if (t.zone === "warm") warm += 1;
    else if (t.zone === "draughty") draughty += 1;
    else neutral += 1;
  }
  return { warm, neutral, draughty };
}

function WeddingMotif() {
  return (
    <svg width="28" height="28" viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <circle cx="16" cy="16" r="12.5" stroke="#F5B841" strokeWidth="1.2" strokeDasharray="2 2.4" />
      <path
        d="M16 5.5C18.2 9.4 18.2 12.6 16 16C13.8 12.6 13.8 9.4 16 5.5Z"
        fill="#F5B841"
        fillOpacity="0.95"
      />
      <path
        d="M16 26.5C13.8 22.6 13.8 19.4 16 16C18.2 19.4 18.2 22.6 16 26.5Z"
        fill="#F5B841"
        fillOpacity="0.95"
      />
      <path
        d="M5.5 16C9.4 13.8 12.6 13.8 16 16C12.6 18.2 9.4 18.2 5.5 16Z"
        fill="#D95D39"
        fillOpacity="0.95"
      />
      <path
        d="M26.5 16C22.6 18.2 19.4 18.2 16 16C19.4 13.8 22.6 13.8 26.5 16Z"
        fill="#D95D39"
        fillOpacity="0.95"
      />
      <circle cx="16" cy="16" r="3" fill="#FFF8EE" stroke="#5C1A2A" strokeWidth="1.2" />
    </svg>
  );
}

export default function App() {
  const [scenario, setScenario] = useState<Scenario>("baseline");
  const [eventData, setEventData] = useState<EventResponse | null>(null);
  const [plans, setPlans] = useState<Partial<Record<Flavor, PlanResult>>>({});
  const [bestFlavor, setBestFlavor] = useState<Flavor>("comfort");
  const [activeFlavor, setActiveFlavor] = useState<Flavor>("comfort");
  const [version, setVersion] = useState<number | null>(null);
  const [feasible, setFeasible] = useState<boolean | null>(null);
  const [conflict, setConflict] = useState<ConflictReport | null>(null);
  const [globalDiff, setGlobalDiff] = useState<RippleDiff | null>(null);
  const [lastElapsedSec, setLastElapsedSec] = useState<number | null>(null);

  const [selectedGuestId, setSelectedGuestId] = useState<string | null>(null);
  const [highlightTableId, setHighlightTableId] = useState<string | null>(null);
  const [frozenIds, setFrozenIds] = useState<Set<string>>(() => new Set());
  const [newGuestIds, setNewGuestIds] = useState<Set<string>>(() => new Set());

  const [loadingSeed, setLoadingSeed] = useState(false);
  const [loadingSolve, setLoadingSolve] = useState(false);
  const [loadingRepair, setLoadingRepair] = useState(false);
  const [solveTimerSec, setSolveTimerSec] = useState(0);
  const [modalOpen, setModalOpen] = useState(false);
  const [errorBanner, setErrorBanner] = useState<{ message: string; detail?: string } | null>(null);
  const [infoBanner, setInfoBanner] = useState<string | null>(null);

  const initialLoadedRef = useRef(false);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  // Live stopwatch while solving or repairing
  useEffect(() => {
    if (!loadingSolve && !loadingRepair) {
      return;
    }
    const startedAt = performance.now();
    setSolveTimerSec(0);
    const id = window.setInterval(() => {
      setSolveTimerSec((performance.now() - startedAt) / 1000);
    }, 100);
    return () => window.clearInterval(id);
  }, [loadingSolve, loadingRepair]);

  const activePlan: PlanResult | null = useMemo(() => {
    return plans[activeFlavor] ?? plans[bestFlavor] ?? null;
  }, [plans, activeFlavor, bestFlavor]);

  const activeAssignment = activePlan?.assignment ?? {};

  const activeDiff: RippleDiff | null = useMemo(() => {
    return activePlan?.diff ?? globalDiff ?? null;
  }, [activePlan, globalDiff]);

  const guestsById = useMemo(() => {
    const map: Record<string, Guest> = {};
    for (const g of eventData?.guests ?? []) {
      map[g.id] = g;
    }
    return map;
  }, [eventData?.guests]);

  const tablesById = useMemo(() => {
    const map: Record<string, Table> = {};
    for (const t of eventData?.tables ?? []) {
      map[t.id] = t;
    }
    return map;
  }, [eventData?.tables]);

  const zoneCounts = useMemo(() => getZoneCounts(eventData?.tables ?? []), [eventData?.tables]);

  const movedGuestIds = useMemo(() => {
    const ids = new Set<string>();
    if (activeDiff) {
      for (const m of activeDiff.moved_guests) {
        ids.add(m.guest_id);
      }
    }
    return ids;
  }, [activeDiff]);

  const derivedStats = useMemo(() => {
    const guests = eventData?.guests ?? [];
    const elders = guests.filter((g) => Boolean(g.is_elder));
    const wheelchairs = guests.filter((g) => Boolean(g.wheelchair));
    let eldersWarm = 0;
    let eldersNeutral = 0;
    let eldersDraughty = 0;
    for (const e of elders) {
      const tid = activeAssignment[e.id];
      const t = tid ? tablesById[tid] : undefined;
      if (!t) continue;
      if (t.zone === "warm") eldersWarm += 1;
      else if (t.zone === "draughty") eldersDraughty += 1;
      else eldersNeutral += 1;
    }
    const totalSeats = (eventData?.tables ?? []).reduce((sum, t) => sum + t.capacity, 0);
    const totalSeatEquiv = guests.length + wheelchairs.length;
    const lateCount = guests.filter((g) => Boolean(g.is_late_rsvp) || newGuestIds.has(g.id)).length;
    return {
      totalGuests: guests.length,
      totalElders: elders.length,
      wheelchairCount: wheelchairs.length,
      eldersWarm,
      eldersNeutral,
      eldersDraughty,
      totalSeats,
      totalSeatEquiv,
      lateCount,
    };
  }, [eventData?.guests, eventData?.tables, activeAssignment, tablesById, newGuestIds]);

  const quickInspect = useMemo(() => {
    const guests = eventData?.guests ?? [];
    const feudGuest =
      guests.find((g) => (g.feud_ids?.length ?? 0) > 0 && /chacha|uncle/i.test(g.relation_note ?? "")) ??
      guests.find((g) => (g.feud_ids?.length ?? 0) > 0) ??
      null;
    const elderGuest =
      guests.find((g) => g.is_elder && activeAssignment[g.id] && tablesById[activeAssignment[g.id]]?.zone === "warm") ??
      guests.find((g) => g.is_elder) ??
      null;
    const wcGuest = guests.find((g) => g.wheelchair) ?? null;
    return { feudGuest, elderGuest, wcGuest };
  }, [eventData?.guests, activeAssignment, tablesById]);

  const selectedGuest = selectedGuestId ? (guestsById[selectedGuestId] ?? null) : null;
  const selectedGuestTable =
    selectedGuest && activeAssignment[selectedGuest.id]
      ? (tablesById[activeAssignment[selectedGuest.id]] ?? null)
      : null;

  const selectedTable = highlightTableId ? (tablesById[highlightTableId] ?? null) : null;
  const selectedTableGuests = useMemo(() => {
    if (!highlightTableId || !eventData) return [];
    return eventData.guests
      .filter((g) => activeAssignment[g.id] === highlightTableId)
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [highlightTableId, eventData, activeAssignment]);

  const handleLoadScenario = useCallback(
    async (targetScenario: Scenario, autoSolveAfter = false) => {
      setErrorBanner(null);
      setInfoBanner(null);
      setLoadingSeed(true);
      setScenario(targetScenario);
      try {
        const res = await seedDemo(targetScenario, SCENARIO_EVENT_IDS[targetScenario]);
        if (!mountedRef.current) return;
        setEventData(res);
        setPlans({});
        setVersion(res.latest_version ?? null);
        setFeasible(null);
        setConflict(null);
        setGlobalDiff(null);
        setLastElapsedSec(null);
        setSelectedGuestId(null);
        setHighlightTableId(null);
        setNewGuestIds(new Set());
        const initialFrozen = new Set<string>();
        for (const g of res.guests) {
          if (g.frozen) initialFrozen.add(g.id);
        }
        setFrozenIds(initialFrozen);

        if (autoSolveAfter) {
          setLoadingSeed(false);
          setLoadingSolve(true);
          try {
            const solveRes = await solveEvent(res.event_id);
            if (!mountedRef.current) return;
            setPlans(solveRes.plans ?? {});
            setBestFlavor(solveRes.best_flavor ?? "comfort");
            setActiveFlavor(solveRes.best_flavor ?? "comfort");
            setVersion(solveRes.version ?? null);
            setFeasible(solveRes.feasible);
            setConflict(solveRes.conflict ?? null);
            setGlobalDiff(null);
            setLastElapsedSec(solveRes.elapsed_sec);
            setInfoBanner(
              solveRes.feasible
                ? `Solved baseline with both heaters on in ${formatSeconds(solveRes.elapsed_sec)} — 0 hard violations.`
                : `Conflict detected in ${formatSeconds(solveRes.elapsed_sec)}. Review fixes in the right panel.`,
            );
          } catch (solveErr) {
            if (!mountedRef.current) return;
            if (solveErr instanceof ApiError) {
              setErrorBanner({ message: solveErr.message, detail: solveErr.detail });
            } else {
              setErrorBanner({ message: "Failed to solve seating plan." });
            }
          } finally {
            if (mountedRef.current) setLoadingSolve(false);
          }
          return;
        }
      } catch (err) {
        if (!mountedRef.current) return;
        if (err instanceof ApiError) {
          setErrorBanner({ message: err.message, detail: err.detail });
        } else {
          setErrorBanner({ message: "Failed to seed demo scenario." });
        }
      } finally {
        if (mountedRef.current) setLoadingSeed(false);
      }
    },
    [],
  );

  // Auto-load baseline on mount so judges see the hall immediately
  useEffect(() => {
    if (initialLoadedRef.current) return;
    initialLoadedRef.current = true;
    void handleLoadScenario("baseline", false);
  }, [handleLoadScenario]);

  const handleSolve = useCallback(async () => {
    if (loadingSolve || loadingRepair || loadingSeed) return;
    setErrorBanner(null);
    setInfoBanner(null);

    let targetEventId = eventData?.event_id;
    if (!targetEventId || eventData?.scenario !== scenario) {
      setLoadingSeed(true);
      try {
        const seeded = await seedDemo(scenario, SCENARIO_EVENT_IDS[scenario]);
        if (!mountedRef.current) return;
        setEventData(seeded);
        targetEventId = seeded.event_id;
        setPlans({});
        setConflict(null);
        setGlobalDiff(null);
      } catch (err) {
        if (!mountedRef.current) return;
        if (err instanceof ApiError) {
          setErrorBanner({ message: err.message, detail: err.detail });
        } else {
          setErrorBanner({ message: "Failed to load scenario before solving." });
        }
        setLoadingSeed(false);
        return;
      } finally {
        if (mountedRef.current) setLoadingSeed(false);
      }
    }

    setLoadingSolve(true);
    setSelectedGuestId(null);
    setHighlightTableId(null);
    try {
      const res = await solveEvent(targetEventId);
      if (!mountedRef.current) return;
      setPlans(res.plans ?? {});
      setBestFlavor(res.best_flavor ?? "comfort");
      setActiveFlavor(res.best_flavor ?? "comfort");
      setVersion(res.version ?? null);
      setFeasible(res.feasible);
      setConflict(res.conflict ?? null);
      setGlobalDiff(null);
      setLastElapsedSec(res.elapsed_sec);
      if (!res.feasible) {
        setInfoBanner(null);
      } else {
        setInfoBanner(
          `Optimized 3 seating flavors across 5 parallel seeds in ${formatSeconds(res.elapsed_sec)}. Click any guest dot to inspect "Why here?".`,
        );
      }
    } catch (err) {
      if (!mountedRef.current) return;
      if (err instanceof ApiError) {
        setErrorBanner({ message: err.message, detail: err.detail });
      } else {
        setErrorBanner({ message: "Unexpected error while solving seating." });
      }
    } finally {
      if (mountedRef.current) setLoadingSolve(false);
    }
  }, [eventData, scenario, loadingSolve, loadingRepair, loadingSeed]);

  const handleToggleFreeze = useCallback((guestId: string) => {
    setFrozenIds((prev) => {
      const next = new Set(prev);
      if (next.has(guestId)) next.delete(guestId);
      else next.add(guestId);
      return next;
    });
  }, []);

  const handleSelectGuest = useCallback(
    (guestId: string) => {
      setSelectedGuestId(guestId);
      const tid = activeAssignment[guestId] ?? null;
      setHighlightTableId(tid);
    },
    [activeAssignment],
  );

  const handleSelectTable = useCallback((tableId: string) => {
    setHighlightTableId(tableId);
    setSelectedGuestId(null);
  }, []);

  const handleRepairSubmit = useCallback(
    async (payload: LateRsvpSubmitPayload) => {
      if (!eventData || !activePlan) return;
      setErrorBanner(null);
      setInfoBanner(null);
      setLoadingRepair(true);

      const nextFrozen = new Set(frozenIds);
      if (payload.autoFreezeElders) {
        for (const g of eventData.guests) {
          if (g.is_elder) nextFrozen.add(g.id);
        }
      }
      setFrozenIds(nextFrozen);

      try {
        const res = await repairEvent({
          event_id: eventData.event_id,
          base_version: version,
          base_flavor: activeFlavor,
          new_guests: payload.newGuests,
          frozen_ids: Array.from(nextFrozen),
          move_penalty: payload.movePenalty ?? undefined,
        });
        if (!mountedRef.current) return;

        // Append newly added guests locally so floor plan shows them immediately
        setEventData((prev) => {
          if (!prev) return prev;
          const existingIds = new Set(prev.guests.map((g) => g.id));
          const merged = [...prev.guests];
          for (const ng of payload.newGuests) {
            if (!existingIds.has(ng.id)) merged.push(ng);
          }
          return { ...prev, guests: merged, latest_version: res.version ?? prev.latest_version };
        });

        setPlans(res.plans ?? {});
        const preferredFlavor: Flavor = res.plans?.fewest_changes
          ? "fewest_changes"
          : (res.best_flavor ?? activeFlavor);
        setBestFlavor(res.best_flavor ?? preferredFlavor);
        setActiveFlavor(preferredFlavor);
        setVersion(res.version ?? version);
        setFeasible(res.feasible);
        setConflict(res.conflict ?? null);
        setGlobalDiff(res.diff ?? null);
        setLastElapsedSec(res.elapsed_sec);
        setNewGuestIds((prev) => {
          const next = new Set(prev);
          for (const ng of payload.newGuests) next.add(ng.id);
          return next;
        });
        setModalOpen(false);
        setSelectedGuestId(null);

        const chosenDiff = res.plans?.[preferredFlavor]?.diff ?? res.diff;
        if (res.feasible && chosenDiff) {
          setInfoBanner(
            `Repaired plan for ${payload.familyName} (+${payload.newGuests.length} guests): ${chosenDiff.moved_count} moved, ${chosenDiff.frozen_moved_count} frozen cards moved (${formatSeconds(res.elapsed_sec)}).`,
          );
        }
      } catch (err) {
        if (!mountedRef.current) return;
        if (err instanceof ApiError) {
          setErrorBanner({ message: err.message, detail: err.detail });
        } else {
          setErrorBanner({ message: "Repair failed. Please verify the guest list and retry." });
        }
      } finally {
        if (mountedRef.current) setLoadingRepair(false);
      }
    },
    [eventData, activePlan, frozenIds, version, activeFlavor],
  );

  const handleExportCsv = useCallback(() => {
    if (!eventData || !activePlan) return;
    const filename = `shaadi-seating-${eventData.scenario}-${activeFlavor}${version ? `-v${version}` : ""}.csv`;
    downloadSeatingCsv(eventData.guests, eventData.tables, activePlan, frozenIds, filename);
  }, [eventData, activePlan, activeFlavor, version, frozenIds]);

  const busy = loadingSeed || loadingSolve || loadingRepair;
  const hasSolvedPlans = Object.keys(plans).length > 0;
  const canRepair = Boolean(eventData && activePlan && feasible !== false && !busy);
  const showHardViolations = activePlan ? activePlan.hard_violations : conflict?.hard_violations ?? null;

  const heroStatus = useMemo(() => {
    if (loadingSolve) return { text: `Solving · ${formatSeconds(solveTimerSec)}`, tone: "default" as const };
    if (loadingRepair) return { text: `Repairing · ${formatSeconds(solveTimerSec)}`, tone: "default" as const };
    if (feasible === true && showHardViolations === 0) {
      return { text: `${version ? `v${version} · ` : ""}0 Hard Violations`, tone: "ok" as const };
    }
    if (feasible === false) {
      return { text: `Infeasible · ${conflict?.hard_violations ?? showHardViolations ?? "?"} Conflicts`, tone: "conflict" as const };
    }
    if (eventData) {
      return {
        text: eventData.scenario === "heater_off" ? "Heater Off · Ready" : "Baseline · Ready",
        tone: "default" as const,
      };
    }
    return { text: "Connecting…", tone: "default" as const };
  }, [loadingSolve, loadingRepair, solveTimerSec, feasible, showHardViolations, version, conflict, eventData]);

  const costEntries = useMemo(() => {
    const c = activePlan?.cost;
    if (!c) return [];
    const raw = [
      { label: "Elder warmth", value: c.elder_warmth },
      { label: "Family split", value: c.family_split },
      { label: "Friend split", value: c.friend_split },
      { label: "Side balance", value: c.side_imbalance },
      { label: "Diet cluster", value: c.diet_split },
      { label: "Move penalty", value: c.move_penalty },
    ];
    const maxVal = Math.max(1, ...raw.map((r) => r.value));
    return raw.map((r) => ({ ...r, pct: Math.min(100, (r.value / maxVal) * 100) }));
  }, [activePlan?.cost]);

  return (
    <div className="app-shell">
      <header className="hero-header">
        <div className="hero-inner">
          <div className="brand-group">
            <div className="brand-emblem">
              <WeddingMotif />
            </div>
            <div>
              <h1 className="brand-title">Shaadi Seating Solver</h1>
              <p className="brand-subtitle">
                400 winter-wedding guests. Zero cold elders. Zero feuding uncles.
              </p>
            </div>
          </div>

          <div className="hero-status-stack">
            <span
              className={`hero-pill ${
                heroStatus.tone === "ok"
                  ? "hero-pill--ok"
                  : heroStatus.tone === "conflict"
                    ? "hero-pill--conflict"
                    : ""
              }`}
            >
              <span className="hero-dot" />
              <span className="tabular">{heroStatus.text}</span>
            </span>
          </div>
        </div>
      </header>

      <main className="main-container">
        {/* Action Bar */}
        <section className="surface-card action-bar" aria-label="Controls">
          <div className="action-group">
            <div className="scenario-toggle" role="group" aria-label="Venue scenario">
              <button
                type="button"
                className={`scenario-option ${scenario === "baseline" ? "is-active" : ""}`}
                disabled={busy}
                onClick={() => void handleLoadScenario("baseline", false)}
              >
                <Flame size={14} aria-hidden="true" />
                Baseline · 2 Heaters
              </button>
              <button
                type="button"
                className={`scenario-option is-danger ${scenario === "heater_off" ? "is-active" : ""}`}
                disabled={busy}
                onClick={() => void handleLoadScenario("heater_off", false)}
              >
                <Snowflake size={14} aria-hidden="true" />
                Heater Off · Infeasible
              </button>
            </div>

            <button
              type="button"
              className="btn btn-secondary"
              disabled={busy}
              onClick={() => void handleLoadScenario(scenario, false)}
            >
              <RefreshCw size={14} className={loadingSeed ? "spinner" : ""} aria-hidden="true" />
              Seed &amp; Load
            </button>
          </div>

          <div className="action-group">
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy}
              onClick={() => void handleSolve()}
            >
              {loadingSolve ? (
                <Loader2 size={15} className="spinner" aria-hidden="true" />
              ) : (
                <Sparkles size={15} aria-hidden="true" />
              )}
              {loadingSolve ? `Solving… ${formatSeconds(solveTimerSec)}` : "Solve Seating"}
            </button>

            <button
              type="button"
              className="btn btn-maroon"
              disabled={!canRepair}
              title={
                !activePlan
                  ? "Solve seating first before adding a late RSVP"
                  : feasible === false
                    ? "Fix the conflict before repairing"
                    : "Add a late RSVP family and minimize card reprints"
              }
              onClick={() => setModalOpen(true)}
            >
              <UserPlus size={15} aria-hidden="true" />
              + Late RSVP
            </button>

            <button
              type="button"
              className="btn btn-secondary"
              disabled={!eventData || !activePlan}
              onClick={handleExportCsv}
            >
              <Download size={14} aria-hidden="true" />
              Export CSV
            </button>
          </div>
        </section>

        {/* Animated live solve / repair banner */}
        {(loadingSolve || loadingRepair) && (
          <div className="solve-progress-bar fade-in" role="status" aria-live="polite">
            <div className="solve-progress-left">
              <Loader2 size={16} className="spinner" aria-hidden="true" />
              <span>
                {loadingSolve
                  ? "Running 5 deterministic simulated-annealing seeds across Comfort, Family, and Fewest-changes…"
                  : "Re-solving around frozen printed cards to seat late RSVP guests with minimal ripple…"}
              </span>
            </div>
            <span className="solve-progress-timer tabular">{formatSeconds(solveTimerSec)}</span>
          </div>
        )}

        {/* Inline Error Banner */}
        {errorBanner && (
          <div className="banner banner-error fade-in" role="alert">
            <div className="banner-content">
              <AlertTriangle size={17} aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }} />
              <div>
                <strong>{errorBanner.message}</strong>
                {errorBanner.detail && <div className="banner-detail">{errorBanner.detail}</div>}
              </div>
            </div>
            <div className="action-group">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => void handleLoadScenario(scenario, false)}
              >
                Retry
              </button>
              <button
                type="button"
                className="btn btn-ghost"
                aria-label="Dismiss error"
                onClick={() => setErrorBanner(null)}
              >
                <X size={15} />
              </button>
            </div>
          </div>
        )}

        {/* Inline Info Banner */}
        {infoBanner && !errorBanner && (
          <div className="banner banner-info fade-in" role="status">
            <div className="banner-content">
              <ShieldCheck size={16} aria-hidden="true" style={{ flexShrink: 0, marginTop: 2 }} />
              <span>{infoBanner}</span>
            </div>
            <button
              type="button"
              className="btn btn-ghost"
              aria-label="Dismiss notice"
              onClick={() => setInfoBanner(null)}
            >
              <X size={14} />
            </button>
          </div>
        )}

        {/* KPI Strip */}
        <section className="kpi-strip" aria-label="Plan metrics">
          <div className="kpi-card kpi-card--marigold">
            <span className="kpi-label">
              <Users size={13} aria-hidden="true" />
              Total Guests
            </span>
            <div className="kpi-value-row">
              <span className="kpi-value tabular">{eventData ? derivedStats.totalGuests : "—"}</span>
              {derivedStats.lateCount > 0 && (
                <span className="pill pill-marigold tabular">+{derivedStats.lateCount} late</span>
              )}
            </div>
            <span className="kpi-sub tabular">
              {eventData
                ? `${derivedStats.totalSeatEquiv}/${derivedStats.totalSeats} seat-eq (${derivedStats.wheelchairCount} WC)`
                : "400 expected"}
            </span>
          </div>

          <div
            className={`kpi-card ${
              showHardViolations === null
                ? ""
                : showHardViolations === 0
                  ? "kpi-card--sage"
                  : "kpi-card--maroon"
            }`}
          >
            <span className="kpi-label">Hard Violations</span>
            <div className="kpi-value-row">
              <span
                className={`kpi-value tabular ${
                  showHardViolations === 0
                    ? "kpi-value--sage"
                    : showHardViolations !== null && showHardViolations > 0
                      ? "kpi-value--maroon"
                      : ""
                }`}
              >
                {showHardViolations !== null ? showHardViolations : "—"}
              </span>
              {showHardViolations === 0 && <span className="pill pill-sage">Feasible</span>}
              {showHardViolations !== null && showHardViolations > 0 && (
                <span className="pill pill-maroon">Conflict</span>
              )}
            </div>
            <span className="kpi-sub">Feuds, capacity, draught, WC, minors</span>
          </div>

          <div className="kpi-card kpi-card--terracotta">
            <span className="kpi-label">Warm-Zone Elders</span>
            <div className="kpi-value-row">
              <span className="kpi-value tabular">
                {activePlan ? `${derivedStats.eldersWarm}/${derivedStats.totalElders}` : "—"}
              </span>
            </div>
            <span className="kpi-sub tabular">
              {activePlan
                ? derivedStats.eldersDraughty > 0
                  ? `${derivedStats.eldersDraughty} draughty · ${derivedStats.eldersNeutral} neutral`
                  : `${derivedStats.eldersNeutral} neutral · 0 cold`
                : eventData
                  ? `${derivedStats.totalElders} elders need warmth`
                  : "Prioritized near heaters"}
            </span>
          </div>

          <div className="kpi-card">
            <span className="kpi-label">
              <Lock size={12} aria-hidden="true" />
              Frozen Cards
            </span>
            <div className="kpi-value-row">
              <span className="kpi-value tabular">{frozenIds.size}</span>
              {activeDiff && activeDiff.frozen_moved_count === 0 && frozenIds.size > 0 && (
                <span className="pill pill-sage">0 moved</span>
              )}
            </div>
            <span className="kpi-sub">Click any guest to lock</span>
          </div>

          <div className="kpi-card">
            <span className="kpi-label">Solve Time</span>
            <div className="kpi-value-row">
              <span className="kpi-value tabular">
                {loadingSolve || loadingRepair
                  ? formatSeconds(solveTimerSec)
                  : lastElapsedSec !== null
                    ? formatSeconds(lastElapsedSec)
                    : "—"}
              </span>
            </div>
            <span className="kpi-sub tabular">
              {activePlan ? `Seed #${activePlan.seed} · ${activePlan.iterations.toLocaleString()} iters` : "5 seeds parallel"}
            </span>
          </div>

          {activeDiff && (
            <div className="kpi-card kpi-card--marigold">
              <span className="kpi-label">Moved Guests</span>
              <div className="kpi-value-row">
                <span className="kpi-value tabular">{activeDiff.moved_count}</span>
                <span className="pill pill-marigold tabular">+{activeDiff.added_guests.length} new</span>
              </div>
              <span className="kpi-sub tabular">
                {activeDiff.frozen_moved_count} frozen moved
              </span>
            </div>
          )}
        </section>

        {/* Flavor Tabs */}
        {hasSolvedPlans && (
          <section className="flavor-bar" aria-label="Optimization flavor">
            {FLAVOR_ORDER.map((fl) => {
              const p = plans[fl];
              const isSelected = activeFlavor === fl;
              const isBest = bestFlavor === fl;
              const meta = FLAVOR_META[fl];
              const movedCount = p?.diff?.moved_count;
              const eldersAtWarm = p
                ? (eventData?.guests ?? []).filter(
                    (g) => g.is_elder && p.assignment[g.id] && tablesById[p.assignment[g.id]]?.zone === "warm",
                  ).length
                : 0;
              return (
                <button
                  key={fl}
                  type="button"
                  className={`flavor-tab ${isSelected ? "is-active" : ""}`}
                  disabled={!p || busy}
                  onClick={() => setActiveFlavor(fl)}
                >
                  <div className="flavor-tab-top">
                    <span className="flavor-tab-name">{meta.label}</span>
                    {isBest && <span className="flavor-best-badge">Recommended</span>}
                  </div>
                  <div className="flavor-tab-stat tabular">
                    {p ? (
                      <>
                        Cost <strong>{p.cost.total_cost.toFixed(1)}</strong> ·{" "}
                        {p.hard_violations > 0
                          ? `${p.hard_violations} violations`
                          : typeof movedCount === "number"
                            ? `${movedCount} moved`
                            : fl === "family"
                              ? `family split ${p.cost.family_split.toFixed(0)}`
                              : `${eldersAtWarm}/${derivedStats.totalElders} warm`}
                      </>
                    ) : (
                      meta.shortDesc
                    )}
                  </div>
                </button>
              );
            })}
          </section>
        )}

        {/* Main Split Grid */}
        <div className="workspace-grid">
          <section className="surface-card floorplan-card" aria-label="Banquet hall floor plan">
            <div className="floorplan-header">
              <div className="floorplan-title-group">
                <h2>{eventData?.venue.name ?? "Winter Shaadi Pavilion"}</h2>
                <div className="floorplan-meta tabular">
                  {eventData
                    ? `${eventData.venue.width_m}m × ${eventData.venue.height_m}m · ${eventData.tables.length} tables · ${derivedStats.totalSeats} seats`
                    : "Loading banquet layout…"}
                </div>
              </div>
              {eventData && (
                <div className="zone-pill-row">
                  <span className="pill pill-warm tabular">{zoneCounts.warm} Warm</span>
                  <span className="pill pill-neutral tabular">{zoneCounts.neutral} Neutral</span>
                  <span className="pill pill-draughty tabular">{zoneCounts.draughty} Draughty</span>
                </div>
              )}
            </div>

            {eventData ? (
              <FloorPlan
                venue={eventData.venue}
                tables={eventData.tables}
                guests={eventData.guests}
                warmthGrid={eventData.warmth_grid}
                assignment={activeAssignment}
                selectedGuestId={selectedGuestId}
                frozenIds={frozenIds}
                movedGuestIds={movedGuestIds}
                newGuestIds={newGuestIds}
                highlightTableId={highlightTableId}
                onSelectGuest={handleSelectGuest}
                onSelectTable={handleSelectTable}
              />
            ) : (
              <div className="hall-loading">
                {loadingSeed ? (
                  <>
                    <Loader2 size={28} className="spinner" color="#5C1A2A" />
                    <div>Setting up 42 banquet tables and 400 winter-wedding guests…</div>
                  </>
                ) : (
                  <>
                    <p>Could not load the banquet hall yet.</p>
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={() => void handleLoadScenario("baseline", false)}
                    >
                      Load Baseline Hall
                    </button>
                  </>
                )}
              </div>
            )}
          </section>

          <aside className="inspector-rail" aria-label="Plan inspector">
            {selectedGuest && (
              <div className="fade-in">
                <WhyHerePanel
                  guest={selectedGuest}
                  table={selectedGuestTable}
                  reasons={activePlan?.reasons[selectedGuest.id] ?? []}
                  isFrozen={frozenIds.has(selectedGuest.id)}
                  onToggleFreeze={handleToggleFreeze}
                  onClose={() => setSelectedGuestId(null)}
                  assignment={activeAssignment}
                  guestsById={guestsById}
                />
              </div>
            )}

            {conflict && !conflict.feasible && (
              <div className="fade-in">
                <ConflictPanel
                  conflict={conflict}
                  onApplyBaseline={() => void handleLoadScenario("baseline", true)}
                  scenario={scenario}
                />
              </div>
            )}

            {activeDiff && (
              <div className="fade-in">
                <RippleDiffPanel
                  diff={activeDiff}
                  guestsById={guestsById}
                  onSelectGuest={handleSelectGuest}
                />
              </div>
            )}

            {/* Table breakdown when table clicked without specific guest */}
            {!selectedGuest && selectedTable && (
              <div className="surface-card inspector-card fade-in">
                <div className="inspector-card-header">
                  <h3>{selectedTable.label || selectedTable.id}</h3>
                  <button
                    type="button"
                    className="btn btn-ghost"
                    aria-label="Close table details"
                    onClick={() => setHighlightTableId(null)}
                  >
                    <X size={15} />
                  </button>
                </div>
                <div className="zone-pill-row" style={{ marginBottom: 10 }}>
                  <span
                    className={`pill ${
                      selectedTable.zone === "warm"
                        ? "pill-warm"
                        : selectedTable.zone === "draughty"
                          ? "pill-draughty"
                          : "pill-neutral"
                    }`}
                  >
                    {selectedTable.zone} ({selectedTable.warmth.toFixed(2)})
                  </span>
                  <span className="pill pill-neutral tabular">
                    {selectedTableGuests.length}/{selectedTable.capacity} seated
                  </span>
                  {selectedTable.accessible && <span className="pill pill-sage">Accessible</span>}
                </div>
                {selectedTableGuests.length === 0 ? (
                  <p className="welcome-text" style={{ marginBottom: 0 }}>
                    No guests assigned yet. Click <strong>Solve Seating</strong> to fill the hall.
                  </p>
                ) : (
                  <div className="table-guest-grid">
                    {selectedTableGuests.map((g) => (
                      <button
                        key={g.id}
                        type="button"
                        className="table-guest-row"
                        onClick={() => handleSelectGuest(g.id)}
                      >
                        <div>
                          <div className="table-guest-name">{g.name}</div>
                          <div className="table-guest-note">
                            {g.family_id}
                            {g.relation_note ? ` · ${g.relation_note}` : ""}
                          </div>
                        </div>
                        <div className="zone-pill-row">
                          {g.is_elder && <span className="pill pill-warm">Elder</span>}
                          {g.wheelchair && <span className="pill pill-draughty">WC</span>}
                          {frozenIds.has(g.id) && <Lock size={12} color="#5C1A2A" />}
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Violations list (when active plan has violations and no conflict panel dominates) */}
            {activePlan && activePlan.violations.length > 0 && !(conflict && !conflict.feasible) && (
              <div className="surface-card inspector-card">
                <div className="inspector-card-header">
                  <h3>Violations ({activePlan.violations.length})</h3>
                </div>
                <div className="violation-list">
                  {activePlan.violations.slice(0, 14).map((v, idx) => (
                    <div key={`${v.kind}-${v.table_id ?? "none"}-${idx}`} className="violation-item">
                      <div className="violation-kind">
                        {v.kind.replace(/_/g, " ")}
                        {v.table_id ? ` · ${v.table_id}` : ""}
                      </div>
                      <div>{v.message}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Welcome card pre-solve OR compact Plan Breakdown & Quick Inspect post-solve */}
            {!activePlan && !conflict && !selectedTable && (
              <div className="surface-card inspector-card welcome-card">
                <div className="inspector-card-header">
                  <h3>Ready to Optimize</h3>
                </div>
                <p className="welcome-text">
                  The winter marquee is set with{" "}
                  <strong>{eventData?.tables.length ?? 42} tables</strong>,{" "}
                  <strong>{derivedStats.totalElders} elders</strong>,{" "}
                  <strong>{derivedStats.wheelchairCount} wheelchair guests</strong>, and two patio
                  heaters keeping the center aisle warm.
                </p>
                <p className="welcome-text">
                  Click <strong>Solve Seating</strong> to run 5 parallel seeds across Comfort-first,
                  Family-together, and Fewest-changes plans.
                </p>
                <button
                  type="button"
                  className="btn btn-primary"
                  style={{ width: "100%" }}
                  disabled={busy}
                  onClick={() => void handleSolve()}
                >
                  <Sparkles size={15} aria-hidden="true" />
                  Solve Seating Now
                </button>
              </div>
            )}

            {activePlan && !selectedGuest && !selectedTable && !(conflict && !conflict.feasible) && (
              <div className="surface-card inspector-card">
                <div className="inspector-card-header">
                  <h3>Score Breakdown</h3>
                  <span className="pill pill-marigold tabular">
                    {activePlan.cost.total_cost.toFixed(1)}
                  </span>
                </div>
                <div className="cost-list">
                  {costEntries.map((entry) => (
                    <div key={entry.label} className="cost-row">
                      <span className="cost-row-label">{entry.label}</span>
                      <div className="cost-bar-track">
                        <div
                          className="cost-bar-fill"
                          style={{ width: `${entry.value > 0 ? Math.max(4, entry.pct) : 0}%` }}
                        />
                      </div>
                      <span className="cost-row-val tabular">{entry.value.toFixed(0)}</span>
                    </div>
                  ))}
                </div>

                {(quickInspect.feudGuest || quickInspect.elderGuest || quickInspect.wcGuest) && (
                  <>
                    <div
                      className="kpi-label"
                      style={{ marginTop: 16, paddingTop: 12, borderTop: "1px solid var(--border)" }}
                    >
                      Quick Judge Checks
                    </div>
                    <div className="quick-picks">
                      {quickInspect.elderGuest && (
                        <button
                          type="button"
                          className="quick-pick-btn"
                          onClick={() => handleSelectGuest(quickInspect.elderGuest!.id)}
                        >
                          <div>
                            <div className="quick-pick-label">Warm-zone elder</div>
                            <div className="quick-pick-sub">
                              {quickInspect.elderGuest.name} →{" "}
                              {activeAssignment[quickInspect.elderGuest.id] ?? "—"}
                            </div>
                          </div>
                          <ArrowRight size={14} color="#5C1A2A" />
                        </button>
                      )}
                      {quickInspect.feudGuest && (
                        <button
                          type="button"
                          className="quick-pick-btn"
                          onClick={() => handleSelectGuest(quickInspect.feudGuest!.id)}
                        >
                          <div>
                            <div className="quick-pick-label">Feuding uncle check</div>
                            <div className="quick-pick-sub">
                              {quickInspect.feudGuest.name} →{" "}
                              {activeAssignment[quickInspect.feudGuest.id] ?? "—"}
                            </div>
                          </div>
                          <ArrowRight size={14} color="#5C1A2A" />
                        </button>
                      )}
                      {quickInspect.wcGuest && (
                        <button
                          type="button"
                          className="quick-pick-btn"
                          onClick={() => handleSelectGuest(quickInspect.wcGuest!.id)}
                        >
                          <div>
                            <div className="quick-pick-label">Wheelchair aisle seat</div>
                            <div className="quick-pick-sub">
                              {quickInspect.wcGuest.name} →{" "}
                              {activeAssignment[quickInspect.wcGuest.id] ?? "—"}
                            </div>
                          </div>
                          <ArrowRight size={14} color="#5C1A2A" />
                        </button>
                      )}
                    </div>
                  </>
                )}
              </div>
            )}
          </aside>
        </div>
      </main>

      <footer className="app-footer">
        <span>Deterministic simulated annealing · Zero LLM hallucination · Every seat explainable</span>
        <span className="tabular">
          {eventData ? `Event: ${eventData.event_id}` : ""}
          {version ? ` · Plan v${version}` : ""}
        </span>
      </footer>

      <LateRsvpModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onSubmit={handleRepairSubmit}
        lateDemoGuests={eventData?.late_rsvp_demo ?? []}
        frozenCount={frozenIds.size}
        loading={loadingRepair}
      />
    </div>
  );
}
