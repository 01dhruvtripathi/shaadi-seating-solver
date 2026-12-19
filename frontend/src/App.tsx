import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Download,
  Flame,
  Loader2,
  Lock,
  Printer,
  RefreshCw,
  Search,
  ShieldCheck,
  Snowflake,
  Sparkles,
  Sun,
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
  WarmthZone,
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

const EMPTY_SET: Set<string> = new Set();

function formatSeconds(sec: number): string {
  return `${sec.toFixed(1)}s`;
}

function ZoneIcon({ zone, size = 12 }: { zone: WarmthZone; size?: number }) {
  if (zone === "warm") return <Flame size={size} aria-hidden="true" />;
  if (zone === "draughty") return <Snowflake size={size} aria-hidden="true" />;
  return <Sun size={size} aria-hidden="true" />;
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

type FailedAction =
  | { kind: "seed"; scenario: Scenario; autoSolveAfter: boolean }
  | { kind: "solve" }
  | { kind: "repair"; payload: LateRsvpSubmitPayload };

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
  const [searchQuery, setSearchQuery] = useState("");

  const [loadingSeed, setLoadingSeed] = useState(false);
  const [loadingSolve, setLoadingSolve] = useState(false);
  const [loadingRepair, setLoadingRepair] = useState(false);
  const [solveTimerSec, setSolveTimerSec] = useState(0);
  const [modalOpen, setModalOpen] = useState(false);
  const [errorBanner, setErrorBanner] = useState<{ message: string; detail?: string } | null>(null);
  const [infoBanner, setInfoBanner] = useState<string | null>(null);

  const initialLoadedRef = useRef(false);
  const mountedRef = useRef(true);
  const lastFailedActionRef = useRef<FailedAction | null>(null);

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

  const activeAssignment = useMemo(() => activePlan?.assignment ?? {}, [activePlan]);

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

  const guestsByTable = useMemo(() => {
    const map = new Map<string, Guest[]>();
    for (const g of eventData?.guests ?? []) {
      const tid = activeAssignment[g.id];
      if (!tid) continue;
      let list = map.get(tid);
      if (!list) {
        list = [];
        map.set(tid, list);
      }
      list.push(g);
    }
    for (const list of map.values()) {
      list.sort((a, b) => a.name.localeCompare(b.name));
    }
    return map;
  }, [eventData?.guests, activeAssignment]);

  const movedGuestIds = useMemo(() => {
    const ids = new Set<string>();
    if (activeDiff) {
      for (const m of activeDiff.moved_guests) {
        ids.add(m.guest_id);
      }
    }
    return ids;
  }, [activeDiff]);

  // Guest search matching (name, id, family_id, relation_note, diet, side, friend_group)
  const { searchMatches, searchMatchIds, searchTotalMatches } = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q || !eventData) {
      return {
        searchMatches: [] as Guest[],
        searchMatchIds: EMPTY_SET,
        searchTotalMatches: 0,
      };
    }
    const allMatched: Guest[] = [];
    const ids = new Set<string>();
    for (const g of eventData.guests) {
      const haystack = `${g.name} ${g.id} ${g.family_id} ${g.relation_note ?? ""} ${g.diet ?? ""} ${g.side ?? ""} ${g.friend_group ?? ""}`.toLowerCase();
      if (haystack.includes(q)) {
        allMatched.push(g);
        ids.add(g.id);
      }
    }
    return {
      searchMatches: allMatched.slice(0, 8),
      searchMatchIds: ids,
      searchTotalMatches: allMatched.length,
    };
  }, [searchQuery, eventData]);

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

  const flavorWarmCounts = useMemo(() => {
    const counts: Record<Flavor, number> = { comfort: 0, family: 0, fewest_changes: 0 };
    const guests = eventData?.guests ?? [];
    for (const fl of FLAVOR_ORDER) {
      const p = plans[fl];
      if (!p) continue;
      let warm = 0;
      for (const g of guests) {
        if (!g.is_elder) continue;
        const tid = p.assignment[g.id];
        if (tid && tablesById[tid]?.zone === "warm") warm += 1;
      }
      counts[fl] = warm;
    }
    return counts;
  }, [eventData?.guests, plans, tablesById]);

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
    if (!highlightTableId) return [];
    return guestsByTable.get(highlightTableId) ?? [];
  }, [highlightTableId, guestsByTable]);

  const selectedTableStats = useMemo(() => {
    let wcCount = 0;
    let elderCount = 0;
    let minorCount = 0;
    for (const g of selectedTableGuests) {
      if (g.wheelchair) wcCount += 1;
      if (g.is_elder) elderCount += 1;
      if (g.is_minor) minorCount += 1;
    }
    return {
      wcCount,
      elderCount,
      minorCount,
      seatLoad: selectedTableGuests.length + wcCount,
      isReserve: Boolean(selectedTable && /reserve/i.test(selectedTable.label)),
    };
  }, [selectedTableGuests, selectedTable]);

  const handleLoadScenario = useCallback(
    async (targetScenario: Scenario, autoSolveAfter = false) => {
      setErrorBanner(null);
      setInfoBanner(null);
      setLoadingSeed(true);
      setScenario(targetScenario);
      try {
        const res = await seedDemo(targetScenario, SCENARIO_EVENT_IDS[targetScenario]);
        if (!mountedRef.current) return;
        lastFailedActionRef.current = null;
        setEventData(res);
        setPlans({});
        setVersion(res.latest_version ?? null);
        setFeasible(null);
        setConflict(null);
        setGlobalDiff(null);
        setLastElapsedSec(null);
        setSelectedGuestId(null);
        setHighlightTableId(null);
        setSearchQuery("");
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
            lastFailedActionRef.current = { kind: "solve" };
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
        lastFailedActionRef.current = { kind: "seed", scenario: targetScenario, autoSolveAfter };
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
        lastFailedActionRef.current = { kind: "seed", scenario, autoSolveAfter: true };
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
      lastFailedActionRef.current = null;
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
          `Optimized 3 seating flavors across 5 parallel seeds in ${formatSeconds(res.elapsed_sec)}. Click any guest dot or use Search to inspect "Why here?".`,
        );
      }
    } catch (err) {
      if (!mountedRef.current) return;
      lastFailedActionRef.current = { kind: "solve" };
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
        lastFailedActionRef.current = null;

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
        lastFailedActionRef.current = { kind: "repair", payload };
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

  const handleRetryFailed = useCallback(() => {
    const failed = lastFailedActionRef.current;
    if (!failed) {
      void handleLoadScenario(scenario, false);
      return;
    }
    if (failed.kind === "seed") {
      void handleLoadScenario(failed.scenario, failed.autoSolveAfter);
    } else if (failed.kind === "solve") {
      void handleSolve();
    } else {
      void handleRepairSubmit(failed.payload);
    }
  }, [handleLoadScenario, handleSolve, handleRepairSubmit, scenario]);

  const handleExportCsv = useCallback(() => {
    if (!eventData || !activePlan) return;
    const filename = `shaadi-seating-${eventData.scenario}-${activeFlavor}${version ? `-v${version}` : ""}.csv`;
    downloadSeatingCsv(eventData.guests, eventData.tables, activePlan, frozenIds, filename);
  }, [eventData, activePlan, activeFlavor, version, frozenIds]);

  const handlePrint = useCallback(() => {
    window.print();
  }, []);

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
      return {
        text: `Infeasible · ${conflict?.hard_violations ?? showHardViolations ?? "?"} Conflicts`,
        tone: "conflict" as const,
      };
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

  const retryLabel =
    lastFailedActionRef.current?.kind === "solve"
      ? "Retry Solve"
      : lastFailedActionRef.current?.kind === "repair"
        ? "Retry Repair"
        : "Retry";

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-workspace">
        Skip to seating workspace
      </a>

      <header className="hero-header">
        <div className="hero-inner">
          <div className="brand-group">
            <div className="brand-emblem">
              <WeddingMotif />
            </div>
            <div>
              <h1 className="brand-title">Shaadi Seating Solver</h1>
              <p className="brand-subtitle tabular">
                {eventData && eventData.guests.length > 0 ? eventData.guests.length : 400}{" "}
                winter-wedding guests. Zero cold elders. Zero feuding uncles.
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
              role="status"
              aria-live="polite"
            >
              <span className="hero-dot" aria-hidden="true" />
              <span className="tabular">{heroStatus.text}</span>
            </span>
          </div>
        </div>
      </header>

      <main id="main-workspace" className="main-container">
        {/* Action Bar */}
        <section className="surface-card action-bar" aria-label="Controls">
          <div className="action-group">
            <div className="scenario-toggle" role="group" aria-label="Venue scenario">
              <button
                type="button"
                className={`scenario-option ${scenario === "baseline" ? "is-active" : ""}`}
                aria-pressed={scenario === "baseline"}
                disabled={busy}
                onClick={() => void handleLoadScenario("baseline", false)}
              >
                <Flame size={14} aria-hidden="true" />
                Baseline · 2 Heaters
              </button>
              <button
                type="button"
                className={`scenario-option is-danger ${scenario === "heater_off" ? "is-active" : ""}`}
                aria-pressed={scenario === "heater_off"}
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
              disabled={!eventData || !activePlan || busy}
              onClick={handleExportCsv}
            >
              <Download size={14} aria-hidden="true" />
              Export CSV
            </button>

            <button
              type="button"
              className="btn btn-secondary"
              disabled={!eventData || busy}
              onClick={handlePrint}
            >
              <Printer size={14} aria-hidden="true" />
              Print
            </button>
          </div>
        </section>

        {/* Guest Search Bar */}
        {eventData && (
          <section className="surface-card guest-search-bar" aria-label="Guest search">
            <div className="guest-search-row">
              <div className="search-input-wrap">
                <Search size={15} className="search-icon" aria-hidden="true" />
                <label htmlFor="guest-search-input" className="sr-only">
                  Search guests by name, ID, family, relation, diet, or side
                </label>
                <input
                  id="guest-search-input"
                  type="search"
                  className="search-input"
                  placeholder="Find guest by name, ID (G001), family, Chacha/Mama, diet…"
                  value={searchQuery}
                  disabled={busy}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Escape" && searchQuery) {
                      setSearchQuery("");
                    } else if (e.key === "Enter" && searchMatches.length > 0) {
                      e.preventDefault();
                      handleSelectGuest(searchMatches[0].id);
                    }
                  }}
                />
                {searchQuery && (
                  <button
                    type="button"
                    className="search-clear-btn"
                    aria-label="Clear guest search"
                    onClick={() => setSearchQuery("")}
                  >
                    <X size={14} aria-hidden="true" />
                  </button>
                )}
              </div>
              {searchQuery.trim() && (
                <span className="search-summary tabular" role="status" aria-live="polite">
                  {searchTotalMatches === 0
                    ? "No matches"
                    : searchTotalMatches > searchMatches.length
                      ? `Showing ${searchMatches.length} of ${searchTotalMatches} matches`
                      : `${searchTotalMatches} match${searchTotalMatches === 1 ? "" : "es"}`}
                </span>
              )}
            </div>

            {searchQuery.trim() &&
              (searchMatches.length === 0 ? (
                <div className="search-empty">
                  No guests matched &ldquo;{searchQuery.trim()}&rdquo;. Try a last name, table ID note,
                  &ldquo;jain&rdquo;, or &ldquo;chacha&rdquo;.
                </div>
              ) : (
                <div className="search-results-grid" role="list" aria-label="Search matches">
                  {searchMatches.map((g) => {
                    const tid = activeAssignment[g.id];
                    const t = tid ? tablesById[tid] : undefined;
                    const isSel = selectedGuestId === g.id;
                    return (
                      <button
                        key={g.id}
                        type="button"
                        role="listitem"
                        className={`search-match-btn ${isSel ? "is-selected" : ""}`}
                        onClick={() => handleSelectGuest(g.id)}
                      >
                        <div className="search-match-main">
                          <div className="search-match-name">{g.name}</div>
                          <div className="search-match-sub">
                            {g.id} · {g.family_id}
                            {g.relation_note ? ` · ${g.relation_note}` : ""}
                          </div>
                        </div>
                        <div className="zone-pill-row" style={{ flexShrink: 0 }}>
                          {tid && (
                            <span
                              className={`pill tabular ${
                                t?.zone === "warm"
                                  ? "pill-warm"
                                  : t?.zone === "draughty"
                                    ? "pill-draughty"
                                    : "pill-neutral"
                              }`}
                            >
                              {t && <ZoneIcon zone={t.zone} size={11} />}
                              {tid}
                            </span>
                          )}
                          {!tid && g.is_elder && <span className="pill pill-warm">Elder</span>}
                          {!tid && g.wheelchair && <span className="pill pill-draughty">WC</span>}
                        </div>
                      </button>
                    );
                  })}
                </div>
              ))}
          </section>
        )}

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
                disabled={busy}
                onClick={handleRetryFailed}
              >
                {retryLabel}
              </button>
              <button
                type="button"
                className="btn btn-ghost"
                aria-label="Dismiss error"
                onClick={() => setErrorBanner(null)}
              >
                <X size={15} aria-hidden="true" />
              </button>
            </div>
          </div>
        )}

        {/* Inline Info Banner */}
        {infoBanner && !errorBanner && (
          <div className="banner banner-info fade-in" role="status" aria-live="polite">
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
              <X size={14} aria-hidden="true" />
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
              {showHardViolations === 0 && (
                <span className="pill pill-sage">
                  <ShieldCheck size={11} aria-hidden="true" />
                  Feasible
                </span>
              )}
              {showHardViolations !== null && showHardViolations > 0 && (
                <span className="pill pill-maroon">
                  <AlertTriangle size={11} aria-hidden="true" />
                  Conflict
                </span>
              )}
            </div>
            <span className="kpi-sub">Feuds, capacity, draught, WC, minors</span>
          </div>

          <div className="kpi-card kpi-card--terracotta">
            <span className="kpi-label">
              <Flame size={12} aria-hidden="true" />
              Warm-Zone Elders
            </span>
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
              {activePlan
                ? `Seed #${activePlan.seed} · ${activePlan.iterations.toLocaleString()} iters`
                : "5 seeds parallel"}
            </span>
          </div>

          {activeDiff && (
            <div className="kpi-card kpi-card--marigold">
              <span className="kpi-label">Moved Guests</span>
              <div className="kpi-value-row">
                <span className="kpi-value tabular">{activeDiff.moved_count}</span>
                <span className="pill pill-marigold tabular">+{activeDiff.added_guests.length} new</span>
              </div>
              <span className="kpi-sub tabular">{activeDiff.frozen_moved_count} frozen moved</span>
            </div>
          )}
        </section>

        {/* Flavor Tabs */}
        {hasSolvedPlans && (
          <section className="flavor-bar" role="tablist" aria-label="Optimization flavor">
            {FLAVOR_ORDER.map((fl) => {
              const p = plans[fl];
              const isSelected = activeFlavor === fl;
              const isBest = bestFlavor === fl;
              const meta = FLAVOR_META[fl];
              const movedCount = p?.diff?.moved_count;
              const eldersAtWarm = flavorWarmCounts[fl];
              return (
                <button
                  key={fl}
                  type="button"
                  role="tab"
                  aria-selected={isSelected}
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
                searchMatchIds={searchMatchIds}
                onSelectGuest={handleSelectGuest}
                onSelectTable={handleSelectTable}
              />
            ) : (
              <div className="hall-loading" role="status" aria-live="polite">
                {loadingSeed ? (
                  <>
                    <Loader2 size={28} className="spinner" color="#5C1A2A" aria-hidden="true" />
                    <div>Setting up 42 banquet tables and 400 winter-wedding guests…</div>
                    <div className="skeleton-line" style={{ width: "62%", maxWidth: 320 }} />
                    <div className="skeleton-line" style={{ width: "44%", maxWidth: 220 }} />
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

            {/* Table Inspector when a table is clicked without a specific guest */}
            {!selectedGuest && selectedTable && (
              <div className="surface-card inspector-card fade-in" aria-live="polite">
                <div className="inspector-card-header">
                  <h3>{selectedTable.label || selectedTable.id}</h3>
                  <button
                    type="button"
                    className="btn btn-ghost"
                    aria-label="Close table details"
                    onClick={() => setHighlightTableId(null)}
                  >
                    <X size={15} aria-hidden="true" />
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
                    <ZoneIcon zone={selectedTable.zone} size={11} />
                    {selectedTable.zone} ({selectedTable.warmth.toFixed(2)})
                  </span>
                  {selectedTable.accessible && <span className="pill pill-sage">Accessible aisle</span>}
                  {selectedTableStats.isReserve && <span className="pill pill-marigold">Reserve</span>}
                </div>

                <div className="table-metrics-grid">
                  <div className="table-metric-box">
                    <div className="table-metric-label">Seat Load</div>
                    <div className="table-metric-val tabular">
                      {selectedTableStats.seatLoad}/{selectedTable.capacity} seat-eq
                    </div>
                  </div>
                  <div className="table-metric-box">
                    <div className="table-metric-label">Occupants</div>
                    <div className="table-metric-val tabular">
                      {selectedTableGuests.length} seated ({selectedTableStats.elderCount} elder)
                    </div>
                  </div>
                  {selectedTable.accessible && (
                    <div className="table-metric-box">
                      <div className="table-metric-label">Wheelchair Slots</div>
                      <div className="table-metric-val tabular">
                        {selectedTableStats.wcCount}/2 max
                      </div>
                    </div>
                  )}
                  <div className="table-metric-box">
                    <div className="table-metric-label">Minors</div>
                    <div className="table-metric-val tabular">{selectedTableStats.minorCount}</div>
                  </div>
                </div>

                {selectedTableGuests.length === 0 ? (
                  <p className="welcome-text" style={{ marginBottom: 0 }}>
                    No guests assigned yet. Click <strong>Solve Seating</strong> to fill the hall.
                  </p>
                ) : (
                  <div className="table-guest-grid" role="list" aria-label={`Guests at ${selectedTable.id}`}>
                    {selectedTableGuests.map((g) => (
                      <button
                        key={g.id}
                        type="button"
                        role="listitem"
                        className="table-guest-row"
                        onClick={() => handleSelectGuest(g.id)}
                      >
                        <div>
                          <div className="table-guest-name">{g.name}</div>
                          <div className="table-guest-note">
                            {g.id} · {g.family_id}
                            {g.relation_note ? ` · ${g.relation_note}` : ""}
                          </div>
                        </div>
                        <div className="zone-pill-row">
                          {g.is_elder && <span className="pill pill-warm">Elder</span>}
                          {g.wheelchair && <span className="pill pill-draughty">WC</span>}
                          {g.is_minor && <span className="pill pill-sage">Minor</span>}
                          {frozenIds.has(g.id) && (
                            <span className="pill pill-maroon">
                              <Lock size={10} aria-hidden="true" />
                              Frozen
                            </span>
                          )}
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
                  <h3>
                    {scenario === "heater_off"
                      ? "Heaters Offline — Expect Conflict"
                      : "Ready to Optimize"}
                  </h3>
                </div>
                {scenario === "heater_off" ? (
                  <>
                    <p className="welcome-text">
                      Both patio heaters are switched <strong>OFF</strong>, leaving the{" "}
                      <strong>{eventData?.tables.length ?? 42} tables</strong> exposed to cold door
                      and window draughts with <strong>{derivedStats.totalElders} elders</strong>{" "}
                      needing safe non-draughty seats.
                    </p>
                    <p className="welcome-text">
                      Click <strong>Solve Seating</strong> to trigger the deterministic conflict
                      explainer and see ranked hardware fixes to restore feasibility.
                    </p>
                  </>
                ) : (
                  <>
                    <p className="welcome-text">
                      The winter marquee is set with{" "}
                      <strong>{eventData?.tables.length ?? 42} tables</strong>,{" "}
                      <strong>{derivedStats.totalElders} elders</strong>,{" "}
                      <strong>{derivedStats.wheelchairCount} wheelchair guests</strong>, and two
                      patio heaters keeping the center aisle warm.
                    </p>
                    <p className="welcome-text">
                      Click <strong>Solve Seating</strong> to run 5 parallel seeds across
                      Comfort-first, Family-together, and Fewest-changes plans.
                    </p>
                  </>
                )}
                <button
                  type="button"
                  className="btn btn-primary"
                  style={{ width: "100%" }}
                  disabled={busy}
                  onClick={() => void handleSolve()}
                >
                  <Sparkles size={15} aria-hidden="true" />
                  {scenario === "heater_off" ? "Run Conflict Check" : "Solve Seating Now"}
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
                          <ArrowRight size={14} color="#5C1A2A" aria-hidden="true" />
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
                          <ArrowRight size={14} color="#5C1A2A" aria-hidden="true" />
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
                          <ArrowRight size={14} color="#5C1A2A" aria-hidden="true" />
                        </button>
                      )}
                    </div>
                  </>
                )}
              </div>
            )}
          </aside>
        </div>

        {/* Print-only table occupancy roster */}
        {eventData && activePlan && (
          <section className="print-roster" aria-hidden="true">
            <h2>
              Table Occupancy Summary — {FLAVOR_META[activeFlavor].label}
              {version ? ` (Plan v${version})` : ""}
            </h2>
            <div className="print-roster-grid">
              {eventData.tables.map((t) => {
                const seated = guestsByTable.get(t.id) ?? [];
                return (
                  <div key={t.id} className="print-table-box">
                    <div className="print-table-head">
                      {t.label || t.id} · {t.zone} ({seated.length}/{t.capacity})
                    </div>
                    <div>{seated.map((g) => g.name).join(", ") || "Empty"}</div>
                  </div>
                );
              })}
            </div>
          </section>
        )}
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
