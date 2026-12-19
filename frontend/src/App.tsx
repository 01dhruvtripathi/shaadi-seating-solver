import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Accessibility,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  ClipboardCopy,
  Cloud,
  Download,
  FileSpreadsheet,
  Flame,
  HeartHandshake,
  HelpCircle,
  Keyboard,
  Link2,
  Loader2,
  Lock,
  Move,
  Play,
  Printer,
  Redo2,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldCheck,
  Snowflake,
  Sparkles,
  Sun,
  Tag,
  Undo2,
  UserPlus,
  Users,
  Wand2,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { ApiError, checkHealth, createCustomEvent, getPlan, repairEvent, seedDemo, solveEvent } from "./api";
import { ConflictPanel } from "./components/ConflictPanel";
import { FloorPlan } from "./components/FloorPlan";
import { HelpTooltip } from "./components/HelpTooltip";
import { RippleDiffPanel } from "./components/RippleDiffPanel";
import { ToastHost, type ToastItem, type ToastKind } from "./components/ToastHost";
import { WhyHerePanel } from "./components/WhyHerePanel";

const ConfirmDialog = lazy(() =>
  import("./components/ConfirmDialog").then((m) => ({ default: m.ConfirmDialog })),
);
const DemoStoryBar = lazy(() =>
  import("./components/DemoStoryBar").then((m) => ({ default: m.DemoStoryBar })),
);
const GuestImportModal = lazy(() =>
  import("./components/GuestImportModal").then((m) => ({ default: m.GuestImportModal })),
);
const GuestManagerModal = lazy(() =>
  import("./components/GuestManagerModal").then((m) => ({ default: m.GuestManagerModal })),
);
const GuidedTour = lazy(() =>
  import("./components/GuidedTour").then((m) => ({ default: m.GuidedTour })),
);
const LateRsvpModal = lazy(() =>
  import("./components/LateRsvpModal").then((m) => ({ default: m.LateRsvpModal })),
);
const PlaceCardsPreviewModal = lazy(() =>
  import("./components/PlaceCardsPreviewModal").then((m) => ({
    default: m.PlaceCardsPreviewModal,
  })),
);
const SetupWizard = lazy(() =>
  import("./components/SetupWizard").then((m) => ({ default: m.SetupWizard })),
);
const WelcomeScreen = lazy(() =>
  import("./components/WelcomeScreen").then((m) => ({ default: m.WelcomeScreen })),
);
const AwsPanel = lazy(() =>
  import("./components/AwsPanel").then((m) => ({ default: m.AwsPanel })),
);
const ComparePanel = lazy(() =>
  import("./components/ComparePanel").then((m) => ({ default: m.ComparePanel })),
);
const ImpactCard = lazy(() =>
  import("./components/ImpactCard").then((m) => ({ default: m.ImpactCard })),
);
const JudgePage = lazy(() =>
  import("./components/JudgePage").then((m) => ({ default: m.JudgePage })),
);
const NotFoundView = lazy(() =>
  import("./components/NotFoundView").then((m) => ({ default: m.NotFoundView })),
);
const ShortcutsModal = lazy(() =>
  import("./components/ShortcutsModal").then((m) => ({ default: m.ShortcutsModal })),
);
import { loadSavedLang, saveLang, t, type Lang } from "./i18n";
import type {
  AwsMeta,
  ConflictReport,
  EventResponse,
  Flavor,
  Guest,
  LateRsvpSubmitPayload,
  PlanResult,
  RippleDiff,
  Scenario,
  Table,
  TimingsMeta,
  Venue,
  WarmthZone,
} from "./types";
import { formatTableDisplay } from "./utils/ceremonyNames";
import { downloadSeatingCsv } from "./utils/csv";
import { DEMO_STORY_STEPS } from "./utils/demoStory";
import {
  HistoryStack,
  checkMove,
  countHardViolationUnits,
  evaluateViolations,
  isElderGuest,
} from "./utils/ruleCheck";
import {
  buildShareUrl,
  copyTextToClipboard,
  formatWhatsAppSummary,
  getEventIdFromUrl,
  setEventIdInUrl,
} from "./utils/share";

const FLAVOR_ORDER: Flavor[] = ["comfort", "family", "fewest_changes"];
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
      <path d="M16 5.5C18.2 9.4 18.2 12.6 16 16C13.8 12.6 13.8 9.4 16 5.5Z" fill="#F5B841" />
      <path d="M16 26.5C13.8 22.6 13.8 19.4 16 16C18.2 19.4 18.2 22.6 16 26.5Z" fill="#F5B841" />
      <path d="M5.5 16C9.4 13.8 12.6 13.8 16 16C12.6 18.2 9.4 18.2 5.5 16Z" fill="#D95D39" />
      <path d="M26.5 16C22.6 18.2 19.4 18.2 16 16C19.4 13.8 22.6 13.8 26.5 16Z" fill="#D95D39" />
      <circle cx="16" cy="16" r="3" fill="#FFF8EE" stroke="#5C1A2A" strokeWidth="1.2" />
    </svg>
  );
}

type FailedAction =
  | { kind: "seed"; scenario: Scenario; autoSolveAfter: boolean }
  | { kind: "solve" }
  | { kind: "repair"; payload: LateRsvpSubmitPayload };

type ConfirmKind = "reset" | "clearGuests" | null;
type AppRoute = "hall" | "judge" | "notfound";
type AwsMetaLike = AwsMeta & {
  api_memory_mb?: number | null;
  state_machine_arn_hint?: string | null;
};

interface RealOfflineSample {
  source?: string;
  generated_at?: string;
  event_id?: string;
  name?: string;
  scenario?: Scenario;
  venue: Venue;
  tables: Table[];
  guests: Guest[];
  warmth_grid: EventResponse["warmth_grid"];
  late_rsvp_demo: Guest[];
  baseline_best_flavor?: Flavor;
  baseline_plans: Partial<Record<Flavor, PlanResult>>;
  repair_plan?: PlanResult | null;
  repair_frozen_ids?: string[];
  heater_off_conflict?: ConflictReport | null;
  timings?: TimingsMeta | null;
}

function parseHashRoute(rawHash: string): AppRoute {
  const h = rawHash.trim().toLowerCase();
  if (!h || h === "#" || h === "#/" || h === "#main-workspace") return "hall";
  if (h === "#judge" || h === "#/judge") return "judge";
  return "notfound";
}

function extractAwsMeta(res: unknown): AwsMetaLike | null {
  if (!res || typeof res !== "object") return null;
  const r = res as { aws_meta?: AwsMetaLike | null; aws?: AwsMetaLike | null };
  return r.aws_meta ?? r.aws ?? null;
}

export default function App() {
  const [lang, setLang] = useState<Lang>(() => loadSavedLang());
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
  const [lastTimings, setLastTimings] = useState<TimingsMeta | null>(null);
  const [lastAwsMeta, setLastAwsMeta] = useState<AwsMetaLike | null>(null);
  const [lastExecutionArn, setLastExecutionArn] = useState<string | null>(null);
  const [solvePulse, setSolvePulse] = useState(0);

  // Hash routing (#judge, 404 unknown hash) + API health + W2–W5 panels
  const [routeHash, setRouteHash] = useState<string>(() =>
    typeof window !== "undefined" ? window.location.hash : "",
  );
  const route = parseHashRoute(routeHash);
  const [healthState, setHealthState] = useState<{
    status: "checking" | "online" | "offline";
    latencyMs: number | null;
  }>({ status: "checking", latencyMs: null });
  const [isOfflineSample, setIsOfflineSample] = useState(false);
  const [loadingOffline, setLoadingOffline] = useState(false);
  const offlineBundleRef = useRef<RealOfflineSample | null>(null);
  const [awsPanelOpen, setAwsPanelOpen] = useState(false);
  const [comparePanelOpen, setComparePanelOpen] = useState(false);
  const [impactOpen, setImpactOpen] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [useCeremonyNames, setUseCeremonyNames] = useState(false);

  const [selectedGuestId, setSelectedGuestId] = useState<string | null>(null);
  const [highlightTableId, setHighlightTableId] = useState<string | null>(null);
  const [frozenIds, setFrozenIds] = useState<Set<string>>(() => new Set());
  const [newGuestIds, setNewGuestIds] = useState<Set<string>>(() => new Set());
  const [searchQuery, setSearchQuery] = useState("");

  // U4 manual editing + 20-step undo/redo history
  const [moveModeGuestId, setMoveModeGuestId] = useState<string | null>(null);
  const [moveWarnings, setMoveWarnings] = useState<string[]>([]);
  const [historyVersion, setHistoryVersion] = useState(0);
  const historyRef = useRef<HistoryStack<Record<string, string>>>(new HistoryStack({}));

  // U1 / U3 / U8 modals & overlays
  const [welcomeBannerDismissed, setWelcomeBannerDismissed] = useState(false);
  const [welcomeModalOpen, setWelcomeModalOpen] = useState(false);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [managerOpen, setManagerOpen] = useState(false);
  const [tourOpen, setTourOpen] = useState(false);
  const [tourStep, setTourStep] = useState(0);
  const [confirmKind, setConfirmKind] = useState<ConfirmKind>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [placeCardsOpen, setPlaceCardsOpen] = useState(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  // U8 demo story state
  const [storyActive, setStoryActive] = useState(false);
  const [storyPaused, setStoryPaused] = useState(false);
  const [storyStepIdx, setStoryStepIdx] = useState(0);
  const storyActionRanRef = useRef(-1);

  const [loadingSeed, setLoadingSeed] = useState(false);
  const [loadingSolve, setLoadingSolve] = useState(false);
  const [loadingRepair, setLoadingRepair] = useState(false);
  const guestsDirtyRef = useRef(false);
  const seedInFlightRef = useRef(false);
  const [loadingCustom, setLoadingCustom] = useState(false);
  const [solveTimerSec, setSolveTimerSec] = useState(0);
  const [errorBanner, setErrorBanner] = useState<{ message: string; detail?: string } | null>(null);
  const [infoBanner, setInfoBanner] = useState<string | null>(null);

  const initialLoadedRef = useRef(false);
  const mountedRef = useRef(true);
  const lastFailedActionRef = useRef<FailedAction | null>(null);
  const toastSeqRef = useRef(1);

  const pushToast = useCallback((message: string, kind: ToastKind = "info", durationMs?: number) => {
    const id = `toast-${toastSeqRef.current++}`;
    setToasts((prev) => [...prev.slice(-3), { id, message, kind, durationMs }]);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    saveLang(lang);
  }, [lang]);

  // Hash routing listener (#judge, unknown hashes -> 404)
  useEffect(() => {
    const onHash = () => setRouteHash(window.location.hash);
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  // Non-blocking GET /health probe on mount for header status chip
  useEffect(() => {
    let cancelled = false;
    void checkHealth().then((res) => {
      if (cancelled || !mountedRef.current) return;
      setHealthState({
        status: res.ok ? "online" : "offline",
        latencyMs: res.latencyMs,
      });
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const navigateHash = useCallback((nextHash: string) => {
    if (typeof window === "undefined") return;
    if (!nextHash) {
      window.history.replaceState(null, "", window.location.pathname + window.location.search);
      setRouteHash("");
    } else {
      window.location.hash = nextHash;
      setRouteHash(nextHash.startsWith("#") ? nextHash : `#${nextHash}`);
    }
  }, []);

  // Live stopwatch while solving or repairing
  useEffect(() => {
    if (!loadingSolve && !loadingRepair) return;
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
    for (const g of eventData?.guests ?? []) map[g.id] = g;
    return map;
  }, [eventData?.guests]);

  const tablesById = useMemo(() => {
    const map: Record<string, Table> = {};
    for (const tb of eventData?.tables ?? []) map[tb.id] = tb;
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
    for (const list of map.values()) list.sort((a, b) => a.name.localeCompare(b.name));
    return map;
  }, [eventData?.guests, activeAssignment]);

  const movedGuestIds = useMemo(() => {
    const ids = new Set<string>();
    if (activeDiff) {
      for (const m of activeDiff.moved_guests) ids.add(m.guest_id);
    }
    return ids;
  }, [activeDiff]);

  // Guest search
  const { searchMatches, searchMatchIds, searchTotalMatches } = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q || !eventData) {
      return { searchMatches: [] as Guest[], searchMatchIds: EMPTY_SET, searchTotalMatches: 0 };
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
    return { searchMatches: allMatched.slice(0, 8), searchMatchIds: ids, searchTotalMatches: allMatched.length };
  }, [searchQuery, eventData]);

  const derivedStats = useMemo(() => {
    const guests = eventData?.guests ?? [];
    const elders = guests.filter((g) => isElderGuest(g));
    const wheelchairs = guests.filter((g) => Boolean(g.wheelchair));
    let eldersWarm = 0;
    let eldersNeutral = 0;
    let eldersDraughty = 0;
    let wcOk = 0;
    let seatedGuests = 0;
    const usedTables = new Set<string>();
    for (const g of guests) {
      const tid = activeAssignment[g.id];
      if (tid) {
        seatedGuests += 1;
        usedTables.add(tid);
      }
    }
    for (const e of elders) {
      const tid = activeAssignment[e.id];
      const tb = tid ? tablesById[tid] : undefined;
      if (!tb) continue;
      if (tb.zone === "warm") eldersWarm += 1;
      else if (tb.zone === "draughty") eldersDraughty += 1;
      else eldersNeutral += 1;
    }
    for (const w of wheelchairs) {
      const tid = activeAssignment[w.id];
      const tb = tid ? tablesById[tid] : undefined;
      if (tb?.accessible) wcOk += 1;
    }
    const totalSeats = (eventData?.tables ?? []).reduce((sum, tb) => sum + tb.capacity, 0);
    const totalSeatEquiv = guests.length + wheelchairs.length;
    const lateCount = guests.filter((g) => Boolean(g.is_late_rsvp) || newGuestIds.has(g.id)).length;
    return {
      totalGuests: guests.length,
      seatedGuests,
      totalElders: elders.length,
      wheelchairCount: wheelchairs.length,
      eldersWarm,
      eldersNeutral,
      eldersDraughty,
      wcOk,
      tablesUsed: usedTables.size,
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
        if (!isElderGuest(g)) continue;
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
      guests.find((g) => isElderGuest(g) && activeAssignment[g.id] && tablesById[activeAssignment[g.id]]?.zone === "warm") ??
      guests.find((g) => isElderGuest(g)) ??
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
      if (isElderGuest(g)) elderCount += 1;
      if (g.is_minor || g.age < 18) minorCount += 1;
    }
    return {
      wcCount,
      elderCount,
      minorCount,
      seatLoad: selectedTableGuests.length + wcCount,
      isReserve: Boolean(selectedTable && /reserve/i.test(selectedTable.label)),
    };
  }, [selectedTableGuests, selectedTable]);

  const formatApiErrorMessage = useCallback(
    (err: unknown, fallbackKey: "errors.generic" | "errors.solveFailed" | "errors.repairFailed" | "errors.createEventFailed") => {
      if (err instanceof ApiError) {
        if (err.status === 0 || err.code === "NETWORK_ERROR") {
          return { message: `${t(lang, "errors.serverUnreachable")} (${err.message})`, detail: err.detail };
        }
        return { message: err.message, detail: err.detail };
      }
      return { message: t(lang, fallbackKey) };
    },
    [lang],
  );

  const origReasonsRef = useRef<Record<string, Record<string, string[]>>>({});

  const resetHistory = useCallback((initialAssignment: Record<string, string>) => {
    origReasonsRef.current = {};
    historyRef.current = new HistoryStack({ ...initialAssignment });
    setHistoryVersion((v) => v + 1);
  }, []);

  const ensureOfflineBundle = useCallback(async (): Promise<RealOfflineSample> => {
    if (offlineBundleRef.current) return offlineBundleRef.current;
    const mod = (await import("./data/offline_sample.json")) as { default: unknown };
    const bundle = mod.default as RealOfflineSample;
    offlineBundleRef.current = bundle;
    return bundle;
  }, []);

  const applyOfflineBaseline = useCallback(
    (sample: RealOfflineSample, clearInfo = true) => {
      const ev: EventResponse = {
        event_id: sample.event_id ?? "offline-demo-baseline",
        name: sample.name ?? "Sharma–Verma Winter Shaadi (Offline Sample)",
        scenario: "baseline",
        venue: sample.venue,
        tables: sample.tables,
        guests: sample.guests,
        warmth_grid: sample.warmth_grid ?? null,
        late_rsvp_demo: sample.late_rsvp_demo ?? [],
        latest_version: 1,
      };
      const bf = sample.baseline_best_flavor ?? "comfort";
      const bp = sample.baseline_plans ?? {};
      const baselineMs =
        typeof sample.timings?.baseline_solve_ms === "number" ? sample.timings.baseline_solve_ms : 444;
      setIsOfflineSample(true);
      setErrorBanner(null);
      if (clearInfo) setInfoBanner(null);
      setMoveWarnings([]);
      setMoveModeGuestId(null);
      setScenario("baseline");
      setEventData(ev);
      setPlans(bp);
      setBestFlavor(bf);
      setActiveFlavor(bf);
      setVersion(1);
      setFeasible(true);
      setConflict(null);
      setGlobalDiff(null);
      setLastElapsedSec(baselineMs / 1000);
      setLastTimings(sample.timings ?? null);
      setLastAwsMeta(null);
      setLastExecutionArn(null);
      setSelectedGuestId(null);
      setHighlightTableId(null);
      setSearchQuery("");
      setNewGuestIds(new Set());
      setFrozenIds(new Set());
      resetHistory(bp[bf]?.assignment ?? {});
      setWelcomeBannerDismissed(true);
      setSolvePulse((n) => n + 1);
      return { ev, plan: bp[bf] ?? null, elapsedSec: baselineMs / 1000 };
    },
    [resetHistory],
  );

  const applyOfflineHeaterOff = useCallback((sample: RealOfflineSample) => {
    const conflictReport = sample.heater_off_conflict ?? null;
    const ms =
      typeof sample.timings?.conflict_explain_ms === "number" ? sample.timings.conflict_explain_ms : 7;
    setIsOfflineSample(true);
    setErrorBanner(null);
    setMoveWarnings([]);
    setMoveModeGuestId(null);
    setScenario("heater_off");
    setEventData((prev) => ({
      event_id: prev?.event_id ?? sample.event_id ?? "offline-demo-baseline",
      name: sample.name ?? "Sharma–Verma Winter Shaadi (Offline Sample)",
      scenario: "heater_off",
      venue: sample.venue,
      tables: sample.tables,
      guests: sample.guests,
      warmth_grid: sample.warmth_grid ?? null,
      late_rsvp_demo: sample.late_rsvp_demo ?? [],
      latest_version: 1,
    }));
    setPlans({});
    setFeasible(false);
    setConflict(conflictReport);
    setGlobalDiff(null);
    setLastElapsedSec(ms / 1000);
    setLastTimings(sample.timings ?? null);
    setInfoBanner(
      lang === "hi"
        ? "ऑफ़लाइन सैंपल: हीटर बंद होने का वास्तविक कॉन्फ़्लिक्ट विश्लेषण दिखाया जा रहा है (लाइव नहीं)।"
        : "Offline sample preview: showing recorded Heater Off conflict report (not live).",
    );
    return { conflict: conflictReport, elapsedSec: ms / 1000 };
  }, [lang]);

  const applyOfflineRepair = useCallback(
    (sample: RealOfflineSample) => {
      const repairPlan = sample.repair_plan ?? null;
      if (!repairPlan) return null;
      const incoming = sample.late_rsvp_demo ?? [];
      const existingIds = new Set(sample.guests.map((g) => g.id));
      const mergedGuests = [...sample.guests, ...incoming.filter((g) => !existingIds.has(g.id))];
      const bf = sample.baseline_best_flavor ?? "comfort";
      const nextPlans: Partial<Record<Flavor, PlanResult>> = {
        ...sample.baseline_plans,
        [bf]: repairPlan,
        fewest_changes: repairPlan,
      };
      const ms = typeof sample.timings?.repair_ms === "number" ? sample.timings.repair_ms : 23;
      setIsOfflineSample(true);
      setErrorBanner(null);
      setScenario("baseline");
      setEventData({
        event_id: sample.event_id ?? "offline-demo-baseline",
        name: sample.name ?? "Sharma–Verma Winter Shaadi (Offline Sample)",
        scenario: "baseline",
        venue: sample.venue,
        tables: sample.tables,
        guests: mergedGuests,
        warmth_grid: sample.warmth_grid ?? null,
        late_rsvp_demo: incoming,
        latest_version: 2,
      });
      setPlans(nextPlans);
      setBestFlavor(bf);
      setActiveFlavor("fewest_changes");
      setVersion(2);
      setFeasible(repairPlan.hard_violations === 0);
      setConflict(null);
      setGlobalDiff(repairPlan.diff ?? null);
      setFrozenIds(new Set(sample.repair_frozen_ids ?? []));
      setNewGuestIds(new Set(repairPlan.diff?.added_guests ?? incoming.map((g) => g.id)));
      setLastElapsedSec(ms / 1000);
      setLastTimings(sample.timings ?? null);
      setModalOpen(false);
      setSelectedGuestId(null);
      resetHistory(repairPlan.assignment);
      setSolvePulse((n) => n + 1);
      setInfoBanner(
        lang === "hi"
          ? `ऑफ़लाइन सैंपल पूर्वावलोकन: +${repairPlan.diff?.added_guests.length ?? incoming.length} देर से आए मेहमान, ${repairPlan.diff?.moved_count ?? 0} बदलाव, ${repairPlan.diff?.frozen_moved_count ?? 0} लॉक सीटें हिलीं (लाइव नहीं)।`
          : `Offline sample preview: recorded late RSVP repair (+${repairPlan.diff?.added_guests.length ?? incoming.length} added, ${repairPlan.diff?.moved_count ?? 0} moved, ${repairPlan.diff?.frozen_moved_count ?? 0} frozen moved — not live).`,
      );
      return {
        diff: repairPlan.diff ?? null,
        hv: repairPlan.hard_violations,
        elapsedSec: ms / 1000,
      };
    },
    [lang, resetHistory],
  );

  const handleLoadOfflineSample = useCallback(async () => {
    setLoadingOffline(true);
    try {
      const sample = await ensureOfflineBundle();
      if (!mountedRef.current) return;
      applyOfflineBaseline(sample, true);
      pushToast(t(lang, "win.offlineBanner"), "warning", 5000);
    } catch {
      if (!mountedRef.current) return;
      pushToast(t(lang, "errors.generic"), "warning");
    } finally {
      if (mountedRef.current) setLoadingOffline(false);
    }
  }, [ensureOfflineBundle, applyOfflineBaseline, pushToast, lang]);

  const applyLocalAssignment = useCallback(
    (
      nextAssignment: Record<string, string>,
      manualMoveInfo?: { guestId: string; fromTable: string; toTable: string; reasons: string[]; ok: boolean },
    ) => {
      if (!eventData) return;
      const evaluated = evaluateViolations(eventData.guests, eventData.tables, nextAssignment, frozenIds, {}, lang);
      const hv = countHardViolationUnits(evaluated);
      setPlans((prev) => {
        const cur = prev[activeFlavor] ?? prev[bestFlavor];
        if (!cur) return prev;
        if (!origReasonsRef.current[activeFlavor]) {
          origReasonsRef.current[activeFlavor] = { ...cur.reasons };
        }
        let nextReasons = cur.reasons;
        if (manualMoveInfo) {
          const header =
            lang === "hi"
              ? t(lang, "why.manualMoveNote")
              : `Moved manually from ${manualMoveInfo.fromTable} to ${manualMoveInfo.toTable}.`;
          const bullets = manualMoveInfo.ok
            ? [header, `Fits all rules at ${manualMoveInfo.toTable}.`]
            : [header, ...manualMoveInfo.reasons];
          nextReasons = { ...cur.reasons, [manualMoveInfo.guestId]: bullets };
        } else {
          const baseReasons = origReasonsRef.current[activeFlavor] ?? {};
          const restored: Record<string, string[]> = { ...baseReasons };
          const origAssign = historyRef.current.past[0] ?? nextAssignment;
          for (const [gid, tid] of Object.entries(nextAssignment)) {
            if (origAssign[gid] && origAssign[gid] !== tid) {
              restored[gid] = [`Moved to ${tid}.`];
            }
          }
          nextReasons = restored;
        }
        const updated: PlanResult = {
          ...cur,
          assignment: nextAssignment,
          reasons: nextReasons,
          violations: evaluated.map(({ kind, table_id, guest_ids, message }) => ({
            kind,
            table_id,
            guest_ids,
            message,
          })),
          hard_violations: hv,
        };
        return { ...prev, [activeFlavor]: updated };
      });
      setFeasible(hv === 0);
    },
    [eventData, activeFlavor, bestFlavor, frozenIds, lang],
  );

  const handleLoadScenario = useCallback(
    async (targetScenario: Scenario, autoSolveAfter = false) => {
      if (seedInFlightRef.current) return;
      if (isOfflineSample) {
        try {
          const sample = await ensureOfflineBundle();
          if (!mountedRef.current) return;
          if (targetScenario === "heater_off") applyOfflineHeaterOff(sample);
          else applyOfflineBaseline(sample, true);
        } catch {
          pushToast(t(lang, "errors.generic"), "warning");
        }
        return;
      }
      seedInFlightRef.current = true;
      guestsDirtyRef.current = false;
      setErrorBanner(null);
      setInfoBanner(null);
      setMoveWarnings([]);
      setMoveModeGuestId(null);
      setLoadingSeed(true);
      setScenario(targetScenario);
      try {
        const startedAt = performance.now();
        const res = await seedDemo(targetScenario, SCENARIO_EVENT_IDS[targetScenario]);
        const seedMs = Math.max(1, Math.round(performance.now() - startedAt));
        if (!mountedRef.current) return;
        setHealthState({ status: "online", latencyMs: seedMs });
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
        resetHistory({});
        const initialFrozen = new Set<string>();
        for (const g of res.guests) {
          if (g.frozen) initialFrozen.add(g.id);
        }
        setFrozenIds(initialFrozen);

        if (autoSolveAfter) {
          setLoadingSeed(false);
          setLoadingSolve(true);
          try {
            const solveStart = performance.now();
            const solveRes = await solveEvent(res.event_id);
            const solveRttMs = Math.max(1, Math.round(performance.now() - solveStart));
            if (!mountedRef.current) return;
            setHealthState({ status: "online", latencyMs: solveRttMs });
            setLastTimings(solveRes.timings ?? null);
            const meta = extractAwsMeta(solveRes);
            setLastAwsMeta(meta);
            setLastExecutionArn(solveRes.execution_arn ?? meta?.execution_arn ?? null);
            setPlans(solveRes.plans ?? {});
            const bf = solveRes.best_flavor ?? "comfort";
            setBestFlavor(bf);
            setActiveFlavor(bf);
            setVersion(solveRes.version ?? null);
            setFeasible(solveRes.feasible);
            setConflict(solveRes.conflict ?? null);
            setGlobalDiff(null);
            setLastElapsedSec(solveRes.elapsed_sec);
            resetHistory(solveRes.plans?.[bf]?.assignment ?? {});
            if (solveRes.feasible) setSolvePulse((n) => n + 1);
            setInfoBanner(
              solveRes.feasible
                ? `Solved baseline with both heaters on in ${formatSeconds(solveRes.elapsed_sec)} — 0 hard violations.`
                : `Conflict detected in ${formatSeconds(solveRes.elapsed_sec)}. Review fixes in the right panel.`,
            );
          } catch (solveErr) {
            if (!mountedRef.current) return;
            if (solveErr instanceof ApiError && (solveErr.status === 0 || solveErr.code === "NETWORK_ERROR")) {
              setHealthState({ status: "offline", latencyMs: null });
            }
            lastFailedActionRef.current = { kind: "solve" };
            setErrorBanner(formatApiErrorMessage(solveErr, "errors.solveFailed"));
          } finally {
            if (mountedRef.current) setLoadingSolve(false);
          }
          return;
        }
      } catch (err) {
        if (!mountedRef.current) return;
        if (err instanceof ApiError && (err.status === 0 || err.code === "NETWORK_ERROR")) {
          setHealthState({ status: "offline", latencyMs: null });
        }
        lastFailedActionRef.current = { kind: "seed", scenario: targetScenario, autoSolveAfter };
        setErrorBanner(formatApiErrorMessage(err, "errors.generic"));
      } finally {
        seedInFlightRef.current = false;
        if (mountedRef.current) setLoadingSeed(false);
      }
    },
    [
      isOfflineSample,
      ensureOfflineBundle,
      applyOfflineBaseline,
      applyOfflineHeaterOff,
      pushToast,
      lang,
      formatApiErrorMessage,
      resetHistory,
    ],
  );

  const handleReconnect = useCallback(async () => {
    setHealthState({ status: "checking", latencyMs: null });
    const res = await checkHealth();
    if (!mountedRef.current) return;
    if (!res.ok) {
      setHealthState({ status: "offline", latencyMs: res.latencyMs });
      pushToast(
        lang === "hi"
          ? "API अभी भी ऑफ़लाइन है — ऑफ़लाइन सैंपल जारी रहेगा।"
          : "API is still offline — staying on the offline sample.",
        "warning",
      );
      return;
    }
    setHealthState({ status: "online", latencyMs: res.latencyMs });
    setIsOfflineSample(false);
    guestsDirtyRef.current = false;
    setErrorBanner(null);
    setInfoBanner(null);
    setLoadingSeed(true);
    try {
      const seeded = await seedDemo("baseline", SCENARIO_EVENT_IDS.baseline);
      if (!mountedRef.current) return;
      setScenario("baseline");
      setEventData(seeded);
      setPlans({});
      setVersion(seeded.latest_version ?? null);
      setFeasible(null);
      setConflict(null);
      setGlobalDiff(null);
      setLastElapsedSec(null);
      setLastTimings(null);
      setLastAwsMeta(null);
      setLastExecutionArn(null);
      setFrozenIds(new Set());
      setNewGuestIds(new Set());
      resetHistory({});
      pushToast(lang === "hi" ? "लाइव API से जुड़ गए।" : "Reconnected to live API.", "success");
    } catch (err) {
      if (!mountedRef.current) return;
      setIsOfflineSample(true);
      setErrorBanner(formatApiErrorMessage(err, "errors.generic"));
    } finally {
      if (mountedRef.current) setLoadingSeed(false);
    }
  }, [lang, pushToast, resetHistory, formatApiErrorMessage]);

  // Resume from ?event=<id> URL param if present, else auto-load baseline
  useEffect(() => {
    if (initialLoadedRef.current) return;
    initialLoadedRef.current = true;
    const sharedId = getEventIdFromUrl();
    if (sharedId) {
      setLoadingSeed(true);
      void getPlan(sharedId)
        .then((res) => {
          if (!mountedRef.current) return;
          setEventData({
            event_id: res.event_id,
            name: res.name,
            scenario: res.scenario,
            venue: res.venue,
            tables: res.tables,
            guests: res.guests,
            warmth_grid: res.warmth_grid,
            late_rsvp_demo: res.late_rsvp_demo,
            latest_version: res.latest_version,
          });
          setScenario(res.scenario === "heater_off" ? "heater_off" : "baseline");
          setPlans(res.plans ?? {});
          const bf = res.best_flavor ?? "comfort";
          setBestFlavor(bf);
          setActiveFlavor(bf);
          setVersion(res.version);
          setFeasible(res.feasible);
          setConflict(res.conflict ?? null);
          setGlobalDiff(res.diff ?? null);
          setLastTimings(res.timings ?? null);
          const meta = extractAwsMeta(res);
          setLastAwsMeta(meta);
          setLastExecutionArn(meta?.execution_arn ?? null);
          setHealthState((prev) => ({ status: "online", latencyMs: prev.latencyMs }));
          resetHistory(res.plans?.[bf]?.assignment ?? {});
          setWelcomeBannerDismissed(true);
          pushToast(`Loaded ${res.name}`, "info");
        })
        .catch(() => {
          if (!mountedRef.current) return;
          setEventIdInUrl(null);
          void handleLoadScenario("baseline", false);
        })
        .finally(() => {
          if (mountedRef.current) setLoadingSeed(false);
        });
      return;
    }
    void handleLoadScenario("baseline", false);
  }, [handleLoadScenario, lang, pushToast, resetHistory]);

  const handleSolveForEvent = useCallback(
    async (
      targetEventId: string,
      opts?: { frozenIds?: string[]; currentAssignment?: Record<string, string> },
    ) => {
      setLoadingSolve(true);
      setSelectedGuestId(null);
      setHighlightTableId(null);
      setMoveWarnings([]);
      setMoveModeGuestId(null);
      try {
        const solveStart = performance.now();
        const res = await solveEvent(targetEventId, opts);
        const solveRttMs = Math.max(1, Math.round(performance.now() - solveStart));
        if (!mountedRef.current) return null;
        setHealthState({ status: "online", latencyMs: solveRttMs });
        setLastTimings(res.timings ?? null);
        const meta = extractAwsMeta(res);
        setLastAwsMeta(meta);
        setLastExecutionArn(res.execution_arn ?? meta?.execution_arn ?? null);
        lastFailedActionRef.current = null;
        setPlans(res.plans ?? {});
        const hasLock = Boolean(opts?.frozenIds?.length && opts?.currentAssignment);
        const bf = hasLock && res.plans?.fewest_changes ? "fewest_changes" : (res.best_flavor ?? "comfort");
        setBestFlavor(res.best_flavor ?? bf);
        setActiveFlavor(bf);
        setVersion(res.version ?? null);
        setFeasible(res.feasible);
        setConflict(res.conflict ?? null);
        setGlobalDiff(null);
        setLastElapsedSec(res.elapsed_sec);
        const nextAssignment = res.plans?.[bf]?.assignment ?? {};
        resetHistory(nextAssignment);
        if (res.feasible) {
          setSolvePulse((n) => n + 1);
          if (hasLock && opts?.frozenIds && opts.currentAssignment) {
            let movedLocked = 0;
            for (const fid of opts.frozenIds) {
              if (
                opts.currentAssignment[fid] &&
                nextAssignment[fid] &&
                opts.currentAssignment[fid] !== nextAssignment[fid]
              ) {
                movedLocked += 1;
              }
            }
            const msg =
              lang === "hi"
                ? `लॉक मेहमान सुरक्षित रखकर प्लान दोबारा बना (${movedLocked} लॉक मेहमान हिले, ${formatSeconds(res.elapsed_sec)})।`
                : `Re-solved around ${opts.frozenIds.length} locked guests — ${movedLocked} locked moved (${formatSeconds(res.elapsed_sec)}).`;
            setInfoBanner(msg);
            pushToast(msg, movedLocked === 0 ? "success" : "warning");
          } else {
            setInfoBanner(
              lang === "hi"
                ? `${formatSeconds(res.elapsed_sec)} में 3 बेहतर प्लान तैयार। कारण देखने के लिए किसी मेहमान पर क्लिक करें।`
                : `Optimized 3 seating flavors across 5 parallel seeds in ${formatSeconds(res.elapsed_sec)}. Click any guest dot or use Search to inspect "Why here?".`,
            );
          }
        } else {
          setInfoBanner(null);
        }
        return res;
      } catch (err) {
        if (!mountedRef.current) return null;
        if (err instanceof ApiError && (err.status === 0 || err.code === "NETWORK_ERROR")) {
          setHealthState({ status: "offline", latencyMs: null });
        }
        lastFailedActionRef.current = { kind: "solve" };
        setErrorBanner(formatApiErrorMessage(err, "errors.solveFailed"));
        return null;
      } finally {
        if (mountedRef.current) setLoadingSolve(false);
      }
    },
    [formatApiErrorMessage, resetHistory, lang, pushToast],
  );

  const handleSolve = useCallback(async () => {
    if (loadingSolve || loadingRepair || loadingSeed || loadingCustom) return;
    if (isOfflineSample) {
      const sample = await ensureOfflineBundle();
      if (!mountedRef.current) return;
      if (scenario === "heater_off") applyOfflineHeaterOff(sample);
      else applyOfflineBaseline(sample, true);
      return;
    }
    setErrorBanner(null);
    setInfoBanner(null);

    let targetEventId = eventData?.event_id;
    const isDemoMismatch =
      eventData &&
      (eventData.event_id === SCENARIO_EVENT_IDS.baseline ||
        eventData.event_id === SCENARIO_EVENT_IDS.heater_off) &&
      eventData.scenario !== scenario;

    if (!targetEventId || isDemoMismatch) {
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
        setErrorBanner(formatApiErrorMessage(err, "errors.generic"));
        setLoadingSeed(false);
        return;
      } finally {
        if (mountedRef.current) setLoadingSeed(false);
      }
    }

    if (guestsDirtyRef.current && eventData) {
      setLoadingCustom(true);
      try {
        const created = await createCustomEvent({
          name: eventData.name,
          venue: eventData.venue,
          tables: eventData.tables,
          guests: eventData.guests,
          late_rsvp_demo: eventData.late_rsvp_demo ?? [],
        });
        if (!mountedRef.current) return;
        guestsDirtyRef.current = false;
        setEventData(created);
        setEventIdInUrl(created.event_id);
        targetEventId = created.event_id;
      } catch (err) {
        if (!mountedRef.current) return;
        setErrorBanner(formatApiErrorMessage(err, "errors.createEventFailed"));
        return;
      } finally {
        if (mountedRef.current) setLoadingCustom(false);
      }
    }

    await handleSolveForEvent(targetEventId);
  }, [
    isOfflineSample,
    ensureOfflineBundle,
    applyOfflineBaseline,
    applyOfflineHeaterOff,
    eventData,
    scenario,
    loadingSolve,
    loadingRepair,
    loadingSeed,
    loadingCustom,
    formatApiErrorMessage,
    handleSolveForEvent,
  ]);

  const handleSaveCustomEvent = useCallback(
    async (payload: { name?: string; venue?: Venue; tables?: Table[]; guests: Guest[] }, autoSolve = false) => {
      if (payload.guests.length === 0) {
        pushToast(t(lang, "import.noValidRows"), "warning");
        return;
      }
      setLoadingCustom(true);
      setErrorBanner(null);
      try {
        const created = await createCustomEvent({
          name: payload.name ?? eventData?.name ?? "My Shaadi Seating Plan",
          venue: payload.venue ?? eventData?.venue,
          tables: payload.tables ?? eventData?.tables,
          guests: payload.guests,
          late_rsvp_demo: eventData?.late_rsvp_demo ?? [],
        });
        if (!mountedRef.current) return;
        guestsDirtyRef.current = false;
        setEventData(created);
        setPlans({});
        setVersion(null);
        setFeasible(null);
        setConflict(null);
        setGlobalDiff(null);
        setSelectedGuestId(null);
        setHighlightTableId(null);
        setFrozenIds(new Set());
        setNewGuestIds(new Set());
        resetHistory({});
        setEventIdInUrl(created.event_id);
        setWizardOpen(false);
        setWelcomeModalOpen(false);
        setWelcomeBannerDismissed(true);
        setInfoBanner(
          lang === "hi"
            ? `${created.guests.length} मेहमान सहेजे गए — तैयार होने पर सीटिंग हल करें।`
            : `Saved ${created.guests.length} guests — click Solve Seating when ready.`,
        );
        pushToast(`Saved ${created.name}`, "success");
        if (autoSolve) {
          await handleSolveForEvent(created.event_id);
        }
      } catch (err) {
        if (!mountedRef.current) return;
        setErrorBanner(formatApiErrorMessage(err, "errors.createEventFailed"));
      } finally {
        if (mountedRef.current) setLoadingCustom(false);
      }
    },
    [eventData, lang, pushToast, formatApiErrorMessage, resetHistory, handleSolveForEvent],
  );

  const handleToggleFreeze = useCallback((guestId: string) => {
    setFrozenIds((prev) => {
      const next = new Set(prev);
      if (next.has(guestId)) next.delete(guestId);
      else next.add(guestId);
      return next;
    });
  }, []);

  const handleMoveGuest = useCallback(
    (guestId: string, targetTableId: string) => {
      if (!eventData || !activePlan) return;
      const fromTableId = activeAssignment[guestId];
      if (!fromTableId || fromTableId === targetTableId) {
        setMoveModeGuestId(null);
        return;
      }
      const check = checkMove(
        eventData.guests,
        eventData.tables,
        activeAssignment,
        guestId,
        targetTableId,
        frozenIds,
        undefined,
        lang,
      );
      if (check.violations.some((v) => v.kind === "frozen_moved")) {
        const msg =
          check.plainReasons[0] ?? t(lang, "rules.frozenMoved", { name: check.movedGuestName });
        pushToast(msg, "warning");
        setMoveWarnings([msg]);
        setMoveModeGuestId(null);
        return;
      }
      const nextAssignment = { ...activeAssignment, [guestId]: targetTableId };
      historyRef.current = historyRef.current.push(nextAssignment);
      setHistoryVersion((v) => v + 1);
      applyLocalAssignment(nextAssignment, {
        guestId,
        fromTable: fromTableId,
        toTable: targetTableId,
        reasons: check.plainReasons,
        ok: check.newViolations.length === 0,
      });
      setHighlightTableId(targetTableId);
      setSelectedGuestId(guestId);
      setMoveModeGuestId(null);
      if (check.newViolations.length > 0) {
        setMoveWarnings(check.plainReasons);
        pushToast(check.plainReasons[0], "warning", 6000);
      } else {
        setMoveWarnings([]);
        pushToast(`Moved ${check.movedGuestName} to ${targetTableId}`, "success");
      }
    },
    [eventData, activePlan, activeAssignment, frozenIds, lang, pushToast, applyLocalAssignment],
  );

  const handleUndo = useCallback(() => {
    if (!historyRef.current.canUndo) return;
    historyRef.current = historyRef.current.undo();
    setHistoryVersion((v) => v + 1);
    applyLocalAssignment(historyRef.current.present);
    setMoveWarnings([]);
    pushToast(t(lang, "toast.undone"), "info", 2500);
  }, [applyLocalAssignment, pushToast]);

  const handleRedo = useCallback(() => {
    if (!historyRef.current.canRedo) return;
    historyRef.current = historyRef.current.redo();
    setHistoryVersion((v) => v + 1);
    applyLocalAssignment(historyRef.current.present);
    setMoveWarnings([]);
    pushToast(t(lang, "toast.redone"), "info", 2500);
  }, [applyLocalAssignment, pushToast]);

  // Keyboard shortcuts: Ctrl+Z / Ctrl+Shift+Z / Escape / "/" search / "?" shortcuts dialog
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inInput = Boolean(target && /INPUT|TEXTAREA|SELECT/.test(target.tagName));
      if (e.key === "Escape" && moveModeGuestId) {
        setMoveModeGuestId(null);
        return;
      }
      if (inInput) return;
      if (e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey) {
        const input = document.getElementById("guest-search-input");
        if (input instanceof HTMLInputElement) {
          e.preventDefault();
          input.focus();
        }
        return;
      }
      if (e.key === "?" && !e.ctrlKey && !e.metaKey && !e.altKey) {
        e.preventDefault();
        setShortcutsOpen((prev) => !prev);
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
        if (e.shiftKey) {
          if (historyRef.current.canRedo) {
            e.preventDefault();
            handleRedo();
          }
        } else if (historyRef.current.canUndo) {
          e.preventDefault();
          handleUndo();
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [moveModeGuestId, handleUndo, handleRedo]);

  const handleSelectGuest = useCallback(
    (guestId: string) => {
      setSelectedGuestId(guestId);
      setMoveModeGuestId(null);
      setMoveWarnings([]);
      const tid = activeAssignment[guestId] ?? null;
      setHighlightTableId(tid);
    },
    [activeAssignment],
  );

  const handleSelectTable = useCallback(
    (tableId: string) => {
      if (moveModeGuestId) {
        handleMoveGuest(moveModeGuestId, tableId);
        return;
      }
      setHighlightTableId(tableId);
      setSelectedGuestId(null);
      setMoveWarnings([]);
    },
    [moveModeGuestId, handleMoveGuest],
  );

  const handleRepairSubmit = useCallback(
    async (payload: LateRsvpSubmitPayload) => {
      if (!eventData || !activePlan) return;
      if (isOfflineSample) {
        const sample = await ensureOfflineBundle();
        if (!mountedRef.current) return;
        applyOfflineRepair(sample);
        return;
      }
      setErrorBanner(null);
      setInfoBanner(null);
      setLoadingRepair(true);

      const nextFrozen = new Set(frozenIds);
      if (payload.autoFreezeElders) {
        for (const g of eventData.guests) {
          if (isElderGuest(g)) nextFrozen.add(g.id);
        }
      }
      setFrozenIds(nextFrozen);

      try {
        const repairStart = performance.now();
        const res = await repairEvent({
          event_id: eventData.event_id,
          base_version: version,
          base_flavor: activeFlavor,
          new_guests: payload.newGuests,
          frozen_ids: Array.from(nextFrozen),
          move_penalty: payload.movePenalty ?? undefined,
        });
        const repairRttMs = Math.max(1, Math.round(performance.now() - repairStart));
        if (!mountedRef.current) return;
        setHealthState({ status: "online", latencyMs: repairRttMs });
        setLastTimings(res.timings ?? null);
        const meta = extractAwsMeta(res);
        setLastAwsMeta(meta);
        setLastExecutionArn(res.execution_arn ?? meta?.execution_arn ?? null);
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
        resetHistory(res.plans?.[preferredFlavor]?.assignment ?? {});
        setNewGuestIds((prev) => {
          const next = new Set(prev);
          for (const ng of payload.newGuests) next.add(ng.id);
          return next;
        });
        setModalOpen(false);
        setSelectedGuestId(null);

        const chosenDiff = res.plans?.[preferredFlavor]?.diff ?? res.diff;
        if (res.feasible && chosenDiff) {
          setSolvePulse((n) => n + 1);
          setInfoBanner(
            `Repaired plan for ${payload.familyName} (+${payload.newGuests.length} guests): ${chosenDiff.moved_count} moved, ${chosenDiff.frozen_moved_count} frozen cards moved (${formatSeconds(res.elapsed_sec)}).`,
          );
        }
      } catch (err) {
        if (!mountedRef.current) return;
        if (err instanceof ApiError && (err.status === 0 || err.code === "NETWORK_ERROR")) {
          setHealthState({ status: "offline", latencyMs: null });
        }
        lastFailedActionRef.current = { kind: "repair", payload };
        setErrorBanner(formatApiErrorMessage(err, "errors.repairFailed"));
      } finally {
        if (mountedRef.current) setLoadingRepair(false);
      }
    },
    [
      isOfflineSample,
      ensureOfflineBundle,
      applyOfflineRepair,
      eventData,
      activePlan,
      frozenIds,
      version,
      activeFlavor,
      formatApiErrorMessage,
      resetHistory,
    ],
  );

  // GuestManager callbacks (keep local state in sync; persist via POST /events when edited)
  const mutateGuestsLocally = useCallback((updater: (prev: Guest[]) => Guest[]) => {
    guestsDirtyRef.current = true;
    setEventData((prev) => (prev ? { ...prev, guests: updater(prev.guests) } : prev));
  }, []);

  const handleAddGuest = useCallback(
    (g: Guest) => {
      mutateGuestsLocally((prev) => [...prev, g]);
      pushToast(t(lang, "toast.guestSaved", { name: g.name }), "success");
    },
    [mutateGuestsLocally, pushToast, lang],
  );

  const handleUpdateGuest = useCallback(
    (updated: Guest) => {
      mutateGuestsLocally((prev) => prev.map((g) => (g.id === updated.id ? updated : g)));
      pushToast(t(lang, "toast.guestSaved", { name: updated.name }), "success");
    },
    [mutateGuestsLocally, pushToast, lang],
  );

  const handleDeleteGuest = useCallback(
    (guestId: string) => {
      const targetName = guestsById[guestId]?.name ?? guestId;
      mutateGuestsLocally((prev) =>
        prev
          .filter((g) => g.id !== guestId)
          .map((g) =>
            g.feud_ids?.includes(guestId)
              ? { ...g, feud_ids: g.feud_ids.filter((id) => id !== guestId) }
              : g,
          ),
      );
      pushToast(t(lang, "toast.guestDeleted", { name: targetName }), "info");
    },
    [guestsById, mutateGuestsLocally, pushToast, lang],
  );

  const handleToggleKeepApart = useCallback(
    (aId: string, bId: string) => {
      if (aId === bId) return;
      mutateGuestsLocally((prev) =>
        prev.map((g) => {
          if (g.id !== aId && g.id !== bId) return g;
          const other = g.id === aId ? bId : aId;
          const cur = g.feud_ids ?? [];
          const has = cur.includes(other);
          return { ...g, feud_ids: has ? cur.filter((id) => id !== other) : [...cur, other] };
        }),
      );
      pushToast(t(lang, "toast.ruleUpdated"), "info");
    },
    [mutateGuestsLocally, pushToast, lang],
  );

  const handleImportGuests = useCallback(
    (imported: Guest[], mode: "append" | "replace") => {
      if (!eventData) return;
      const merged = mode === "replace" ? imported : [...eventData.guests, ...imported];
      setImportOpen(false);
      if (!wizardOpen) {
        void handleSaveCustomEvent({ guests: merged, name: eventData.name }, false);
      } else {
        setEventData((prev) => (prev ? { ...prev, guests: merged } : prev));
        pushToast(t(lang, "wizard.loadedCount", { count: merged.length }), "success");
      }
    },
    [eventData, wizardOpen, handleSaveCustomEvent, pushToast, lang],
  );

  const handleRetryFailed = useCallback(() => {
    const failed = lastFailedActionRef.current;
    if (!failed) {
      void handleLoadScenario(scenario, false);
      return;
    }
    if (failed.kind === "seed") void handleLoadScenario(failed.scenario, failed.autoSolveAfter);
    else if (failed.kind === "solve") void handleSolve();
    else void handleRepairSubmit(failed.payload);
  }, [handleLoadScenario, handleSolve, handleRepairSubmit, scenario]);

  const handleReSolveAroundLocked = useCallback(() => {
    if (!eventData) return;
    if (frozenIds.size > 0 && activePlan && Object.keys(activeAssignment).length > 0) {
      setErrorBanner(null);
      setInfoBanner(null);
      void handleSolveForEvent(eventData.event_id, {
        frozenIds: Array.from(frozenIds),
        currentAssignment: activeAssignment,
      });
      return;
    }
    void handleSolve();
  }, [eventData, frozenIds, activePlan, activeAssignment, handleSolveForEvent, handleSolve]);

  const handleCopySummary = useCallback(async () => {
    if (!eventData) return;
    const url = buildShareUrl(eventData.event_id);
    const text = formatWhatsAppSummary({
      eventName: eventData.name || "Shaadi Seating Plan",
      totalGuests: derivedStats.totalGuests,
      rulesBroken: activePlan ? activePlan.hard_violations : (conflict?.hard_violations ?? 0),
      warmElders: derivedStats.eldersWarm,
      totalElders: derivedStats.totalElders,
      wcOk: derivedStats.wcOk,
      totalWc: derivedStats.wheelchairCount,
      tablesUsed: derivedStats.tablesUsed,
      shareUrl: url,
      lang,
    });
    const ok = await copyTextToClipboard(text);
    pushToast(t(lang, ok ? "toast.summaryCopied" : "toast.copyFailed"), ok ? "success" : "warning");
  }, [eventData, derivedStats, activePlan, conflict, lang, pushToast]);

  const handleCopyShareLink = useCallback(async () => {
    if (!eventData) return;
    setEventIdInUrl(eventData.event_id);
    const ok = await copyTextToClipboard(buildShareUrl(eventData.event_id));
    pushToast(t(lang, ok ? "toast.linkCopied" : "toast.copyFailed"), ok ? "success" : "warning");
  }, [eventData, pushToast, lang]);

  const handleExportCsv = useCallback(() => {
    if (!eventData || !activePlan) return;
    const filename = `shaadi-seating-${eventData.scenario}-${activeFlavor}${version ? `-v${version}` : ""}.csv`;
    downloadSeatingCsv(eventData.guests, eventData.tables, activePlan, frozenIds, filename);
  }, [eventData, activePlan, activeFlavor, version, frozenIds]);

  const handlePrint = useCallback(() => {
    window.print();
  }, []);

  // Judge verification (#judge) proof callbacks — real API/solver or explicit offline sample
  const handleJudgeBaselineSolve = useCallback(async () => {
    if (isOfflineSample) {
      const sample = await ensureOfflineBundle();
      if (!mountedRef.current) return null;
      const applied = applyOfflineBaseline(sample, true);
      if (!applied.plan) return null;
      return { event: applied.ev, plan: applied.plan, elapsedSec: applied.elapsedSec };
    }
    try {
      const seeded = await seedDemo("baseline", SCENARIO_EVENT_IDS.baseline);
      if (!mountedRef.current) return null;
      const solveStart = performance.now();
      const solved = await solveEvent(seeded.event_id);
      const rttMs = Math.max(1, Math.round(performance.now() - solveStart));
      if (!mountedRef.current) return null;
      const bf = solved.best_flavor ?? "comfort";
      const chosenPlan = solved.plans?.[bf];
      if (!chosenPlan) return null;
      const meta = extractAwsMeta(solved);
      setHealthState({ status: "online", latencyMs: rttMs });
      setLastTimings(solved.timings ?? null);
      setLastAwsMeta(meta);
      setLastExecutionArn(solved.execution_arn ?? meta?.execution_arn ?? null);
      setScenario("baseline");
      setEventData(seeded);
      setPlans(solved.plans ?? {});
      setBestFlavor(bf);
      setActiveFlavor(bf);
      setVersion(solved.version ?? null);
      setFeasible(solved.feasible);
      setConflict(solved.conflict ?? null);
      setGlobalDiff(null);
      setLastElapsedSec(solved.elapsed_sec);
      setNewGuestIds(new Set());
      resetHistory(chosenPlan.assignment);
      if (solved.feasible) setSolvePulse((n) => n + 1);
      return { event: seeded, plan: chosenPlan, elapsedSec: solved.elapsed_sec };
    } catch (err) {
      if (err instanceof ApiError && (err.status === 0 || err.code === "NETWORK_ERROR")) {
        setHealthState({ status: "offline", latencyMs: null });
      }
      return null;
    }
  }, [isOfflineSample, ensureOfflineBundle, applyOfflineBaseline, resetHistory]);

  const handleJudgeLateRsvpProof = useCallback(async () => {
    if (isOfflineSample) {
      const sample = await ensureOfflineBundle();
      if (!mountedRef.current) return null;
      return applyOfflineRepair(sample);
    }
    try {
      const seeded = await seedDemo("baseline", SCENARIO_EVENT_IDS.baseline);
      if (!mountedRef.current) return null;
      const solved = await solveEvent(seeded.event_id);
      if (!mountedRef.current) return null;
      const bf = solved.best_flavor ?? "comfort";
      const elderIds = seeded.guests.filter((g) => isElderGuest(g)).map((g) => g.id);
      const lateGuests = seeded.late_rsvp_demo ?? [];
      if (lateGuests.length === 0) return null;
      const repStart = performance.now();
      const rep = await repairEvent({
        event_id: seeded.event_id,
        base_version: solved.version,
        base_flavor: bf,
        new_guests: lateGuests,
        frozen_ids: elderIds,
      });
      const rttMs = Math.max(1, Math.round(performance.now() - repStart));
      if (!mountedRef.current) return null;
      const meta = extractAwsMeta(rep);
      setHealthState({ status: "online", latencyMs: rttMs });
      setLastTimings(rep.timings ?? null);
      setLastAwsMeta(meta);
      setLastExecutionArn(rep.execution_arn ?? meta?.execution_arn ?? null);
      const preferred: Flavor = rep.plans?.fewest_changes ? "fewest_changes" : (rep.best_flavor ?? bf);
      const chosenPlan = rep.plans?.[preferred];
      const chosenDiff = chosenPlan?.diff ?? rep.diff ?? null;
      setEventData({
        ...seeded,
        guests: [...seeded.guests, ...lateGuests],
        latest_version: rep.version ?? seeded.latest_version,
      });
      setScenario("baseline");
      setPlans(rep.plans ?? {});
      setBestFlavor(rep.best_flavor ?? preferred);
      setActiveFlavor(preferred);
      setVersion(rep.version ?? null);
      setFeasible(rep.feasible);
      setConflict(rep.conflict ?? null);
      setGlobalDiff(chosenDiff);
      setFrozenIds(new Set(elderIds));
      setNewGuestIds(new Set(lateGuests.map((g) => g.id)));
      setLastElapsedSec(rep.elapsed_sec);
      resetHistory(chosenPlan?.assignment ?? {});
      if (rep.feasible) setSolvePulse((n) => n + 1);
      return {
        diff: chosenDiff,
        hv: chosenPlan?.hard_violations ?? (rep.feasible ? 0 : 1),
        elapsedSec: rep.elapsed_sec,
      };
    } catch (err) {
      if (err instanceof ApiError && (err.status === 0 || err.code === "NETWORK_ERROR")) {
        setHealthState({ status: "offline", latencyMs: null });
      }
      return null;
    }
  }, [isOfflineSample, ensureOfflineBundle, applyOfflineRepair, resetHistory]);

  const handleJudgeConflictProof = useCallback(async () => {
    if (isOfflineSample) {
      const sample = await ensureOfflineBundle();
      if (!mountedRef.current) return null;
      return applyOfflineHeaterOff(sample);
    }
    try {
      const seeded = await seedDemo("heater_off", SCENARIO_EVENT_IDS.heater_off);
      if (!mountedRef.current) return null;
      const start = performance.now();
      const solved = await solveEvent(seeded.event_id);
      const rttMs = Math.max(1, Math.round(performance.now() - start));
      if (!mountedRef.current) return null;
      const meta = extractAwsMeta(solved);
      setHealthState({ status: "online", latencyMs: rttMs });
      setLastTimings(solved.timings ?? null);
      setLastAwsMeta(meta);
      setLastExecutionArn(solved.execution_arn ?? meta?.execution_arn ?? null);
      setScenario("heater_off");
      setEventData(seeded);
      setPlans(solved.plans ?? {});
      setVersion(solved.version ?? null);
      setFeasible(solved.feasible);
      setConflict(solved.conflict ?? null);
      setGlobalDiff(null);
      setLastElapsedSec(solved.elapsed_sec);
      return { conflict: solved.conflict ?? null, elapsedSec: solved.elapsed_sec };
    } catch (err) {
      if (err instanceof ApiError && (err.status === 0 || err.code === "NETWORK_ERROR")) {
        setHealthState({ status: "offline", latencyMs: null });
      }
      return null;
    }
  }, [isOfflineSample, ensureOfflineBundle, applyOfflineHeaterOff]);

  // U8 Demo Story step driver
  const runStoryStep = useCallback(
    async (idx: number) => {
      const step = DEMO_STORY_STEPS[idx];
      if (!step) return;
      if (step.action === "solve") {
        await handleLoadScenario("baseline", true);
      } else if (step.action === "inspect_elder") {
        if (quickInspect.elderGuest) {
          setSelectedGuestId(quickInspect.elderGuest.id);
          setHighlightTableId(activeAssignment[quickInspect.elderGuest.id] ?? null);
        }
      } else if (step.action === "heater_off_conflict") {
        await handleLoadScenario("heater_off", true);
      } else if (step.action === "restore_and_repair") {
        const res = await seedDemo("baseline", SCENARIO_EVENT_IDS.baseline);
        if (!mountedRef.current) return;
        setEventData(res);
        setScenario("baseline");
        const solved = await solveEvent(res.event_id);
        if (!mountedRef.current) return;
        const bf = solved.best_flavor ?? "comfort";
        const elderIds = res.guests.filter((g) => isElderGuest(g)).map((g) => g.id);
        setFrozenIds(new Set(elderIds));
        if (res.late_rsvp_demo.length > 0 && solved.version !== null) {
          const rep = await repairEvent({
            event_id: res.event_id,
            base_version: solved.version,
            base_flavor: bf,
            new_guests: res.late_rsvp_demo,
            frozen_ids: elderIds,
          });
          if (!mountedRef.current) return;
          setEventData((prev) => (prev ? { ...prev, guests: [...prev.guests, ...res.late_rsvp_demo] } : prev));
          setPlans(rep.plans ?? {});
          setActiveFlavor(rep.plans?.fewest_changes ? "fewest_changes" : (rep.best_flavor ?? bf));
          setBestFlavor(rep.best_flavor ?? bf);
          setVersion(rep.version);
          setFeasible(rep.feasible);
          setConflict(null);
          setGlobalDiff(rep.diff ?? null);
          setLastElapsedSec(rep.elapsed_sec);
          setNewGuestIds(new Set(res.late_rsvp_demo.map((g) => g.id)));
        }
      } else if (step.action === "summary") {
        setSelectedGuestId(null);
        setHighlightTableId(null);
      }
    },
    [handleLoadScenario, quickInspect.elderGuest, activeAssignment],
  );

  useEffect(() => {
    if (!storyActive) return;
    if (storyActionRanRef.current !== storyStepIdx) {
      storyActionRanRef.current = storyStepIdx;
      void runStoryStep(storyStepIdx);
    }
    if (storyPaused) return;
    const step = DEMO_STORY_STEPS[storyStepIdx];
    const timer = window.setTimeout(() => {
      if (storyStepIdx >= DEMO_STORY_STEPS.length - 1) {
        setStoryActive(false);
        setStoryStepIdx(0);
        storyActionRanRef.current = -1;
      } else {
        setStoryStepIdx((s) => s + 1);
      }
    }, step.durationMs);
    return () => window.clearTimeout(timer);
  }, [storyActive, storyPaused, storyStepIdx, runStoryStep]);

  const busy = loadingSeed || loadingSolve || loadingRepair || loadingCustom;
  const hasSolvedPlans = Object.keys(plans).length > 0;
  const canRepair = Boolean(eventData && activePlan && feasible !== false && !busy);
  const showHardViolations = activePlan ? activePlan.hard_violations : (conflict?.hard_violations ?? null);

  // Real timed step indicator while solving
  const solvePhaseIdx = solveTimerSec < 0.7 ? 0 : solveTimerSec < 2.2 ? 1 : 2;
  const solveStepLabels = [
    t(lang, "progress.checkingRules"),
    t(lang, "progress.tryingLayouts"),
    t(lang, "progress.pickingBest"),
  ];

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
      { label: lang === "hi" ? t(lang, "why.disruptionCost") : "Disruption cost", value: c.move_penalty },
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

  const hasSheetSelection = Boolean(selectedGuest || selectedTable);
  const canUndo = historyVersion >= 0 && historyRef.current.canUndo;
  const canRedo = historyVersion >= 0 && historyRef.current.canRedo;

  const flavorLabel = (fl: Flavor) => {
    if (lang === "hi") {
      if (fl === "comfort") return t(lang, "flavors.comfortShort");
      if (fl === "family") return t(lang, "flavors.familyShort");
      return t(lang, "flavors.fewestChangesShort");
    }
    if (fl === "comfort") return "Comfort-first";
    if (fl === "family") return "Family-together";
    return "Fewest-changes";
  };

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-workspace">
        Skip to seating workspace
      </a>

      <header className="hero-header">
        <div className="hero-inner">
          <div className="brand-group">
            <button
              type="button"
              className="brand-emblem"
              aria-label="Open welcome screen"
              onClick={() => setWelcomeModalOpen(true)}
              style={{ cursor: "pointer" }}
            >
              <WeddingMotif />
            </button>
            <div>
              <h1 className="brand-title">
                {lang === "hi" ? t(lang, "brand.title") : "Shaadi Seating Solver"}
              </h1>
              <p className="brand-subtitle tabular">
                {lang === "hi"
                  ? t(lang, "brand.subtitle")
                  : `${eventData && eventData.guests.length > 0 ? eventData.guests.length : 400} winter-wedding guests. Zero cold elders. Zero feuding uncles.`}
              </p>
            </div>
          </div>

          <div className="hero-status-stack">
            <span className="aws-header-chip">{t(lang, "brand.awsBadges")}</span>
            <span
              className={`api-status-chip api-status-chip--${healthState.status}`}
              aria-label={
                healthState.status === "online"
                  ? `${t(lang, "win.apiOnline")}${healthState.latencyMs ? ` ${healthState.latencyMs}ms` : ""}`
                  : healthState.status === "offline"
                    ? t(lang, "win.apiOffline")
                    : t(lang, "win.apiChecking")
              }
            >
              {healthState.status === "online" ? (
                <Wifi size={12} aria-hidden="true" />
              ) : healthState.status === "offline" ? (
                <WifiOff size={12} aria-hidden="true" />
              ) : (
                <Loader2 size={12} className="spinner" aria-hidden="true" />
              )}
              <span className="tabular">
                {healthState.status === "online"
                  ? `${t(lang, "win.apiOnline")}${healthState.latencyMs ? ` · ${healthState.latencyMs}ms` : ""}`
                  : healthState.status === "offline"
                    ? t(lang, "win.apiOffline")
                    : t(lang, "win.apiChecking")}
              </span>
            </span>
            <a
              href="#judge"
              className={`hero-judge-link ${route === "judge" ? "is-active" : ""}`}
            >
              {t(lang, "win.forJudges")}
            </a>
            <button
              type="button"
              className="lang-toggle"
              aria-label={t(lang, "brand.langToggleAria")}
              onClick={() => setLang((prev) => (prev === "en" ? "hi" : "en"))}
            >
              {t(lang, "brand.langToggle")}
            </button>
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
        {/* Prominent honest banner whenever viewing offline sample data */}
        {isOfflineSample && (
          <div className="banner banner-offline fade-in" role="status" aria-live="polite">
            <div className="banner-content">
              <WifiOff size={17} aria-hidden="true" style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                <strong>{t(lang, "win.offlineBanner")}</strong>
                <div className="banner-detail">{t(lang, "win.offlineDetail")}</div>
              </div>
            </div>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={loadingSeed || healthState.status === "checking"}
              onClick={() => void handleReconnect()}
            >
              <RefreshCw size={14} aria-hidden="true" />
              {t(lang, "win.reconnect")}
            </button>
          </div>
        )}

        {route === "judge" ? (
          <Suspense
            fallback={
              <section className="surface-card hall-loading" role="status" aria-live="polite">
                <Loader2 size={24} className="spinner" color="#5C1A2A" aria-hidden="true" />
              </section>
            }
          >
            <JudgePage
              lang={lang}
              eventData={eventData}
              activePlan={activePlan}
              plans={plans}
              conflict={conflict}
              isOfflineSample={isOfflineSample}
              onRunBaselineSolve={handleJudgeBaselineSolve}
              onRunLateRsvpProof={handleJudgeLateRsvpProof}
              onRunConflictProof={handleJudgeConflictProof}
              onInspectGuest={handleSelectGuest}
              onBackToHall={() => navigateHash("")}
            />
          </Suspense>
        ) : route === "notfound" ? (
          <Suspense
            fallback={
              <section className="surface-card hall-loading" role="status" aria-live="polite">
                <Loader2 size={24} className="spinner" color="#5C1A2A" aria-hidden="true" />
              </section>
            }
          >
            <NotFoundView
              lang={lang}
              routeHash={routeHash}
              onGoHome={() => navigateHash("")}
            />
          </Suspense>
        ) : (
          <>
        {/* Compact non-blocking U1 Welcome Ribbon (before solve) */}
        {!welcomeBannerDismissed && !hasSolvedPlans && !conflict && (
          <section className="welcome-ribbon fade-in" aria-label="Quick start">
            <div className="welcome-ribbon-copy">
              <h2 className="welcome-ribbon-title">{t(lang, "welcome.title")}</h2>
              <p className="welcome-ribbon-text">{t(lang, "welcome.subtitle")}</p>
            </div>
            <div className="welcome-ribbon-actions">
              <button
                type="button"
                className="btn btn-primary"
                disabled={busy}
                onClick={() => {
                  setWelcomeBannerDismissed(true);
                  void handleLoadScenario("baseline", true);
                }}
              >
                <Sparkles size={14} aria-hidden="true" />
                {t(lang, "welcome.tryDemo")}
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={busy || !eventData}
                onClick={() => setWizardOpen(true)}
              >
                <Wand2 size={14} aria-hidden="true" />
                {t(lang, "welcome.startCustom")}
              </button>
              <button
                type="button"
                className="util-btn"
                onClick={() => {
                  setTourStep(0);
                  setTourOpen(true);
                }}
              >
                <HelpCircle size={13} aria-hidden="true" />
                {t(lang, "actions.takeTour")}
              </button>
              <button
                type="button"
                className="btn btn-ghost"
                aria-label={t(lang, "welcome.dismiss")}
                onClick={() => setWelcomeBannerDismissed(true)}
              >
                <X size={15} aria-hidden="true" />
              </button>
            </div>
          </section>
        )}

        {/* Primary Action Bar */}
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
                {lang === "hi" ? t(lang, "toolbar.baseline") : "Baseline · 2 Heaters"}
              </button>
              <button
                type="button"
                className={`scenario-option is-danger ${scenario === "heater_off" ? "is-active" : ""}`}
                aria-pressed={scenario === "heater_off"}
                disabled={busy}
                onClick={() => void handleLoadScenario("heater_off", false)}
              >
                <Snowflake size={14} aria-hidden="true" />
                {lang === "hi" ? t(lang, "toolbar.heaterOff") : "Heater Off · Infeasible"}
              </button>
            </div>

            <button
              type="button"
              className="btn btn-secondary"
              disabled={busy}
              onClick={() => void handleLoadScenario(scenario, false)}
            >
              <RefreshCw size={14} className={loadingSeed ? "spinner" : ""} aria-hidden="true" />
              {lang === "hi" ? t(lang, "toolbar.seedLoad") : "Seed & Load"}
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
              {loadingSolve
                ? `${lang === "hi" ? "हल हो रहा है…" : "Solving…"} ${formatSeconds(solveTimerSec)}`
                : lang === "hi"
                  ? t(lang, "toolbar.solve")
                  : "Solve Seating"}
            </button>

            <button
              type="button"
              className="btn btn-maroon"
              data-tour="late-rsvp"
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
              {lang === "hi" ? `+ ${t(lang, "toolbar.lateRsvp")}` : "+ Late RSVP"}
            </button>

            <button
              type="button"
              className="btn btn-secondary"
              data-tour="export"
              disabled={!eventData || !activePlan || busy}
              onClick={handleExportCsv}
            >
              <Download size={14} aria-hidden="true" />
              {lang === "hi" ? t(lang, "toolbar.exportCsv") : "Export CSV"}
            </button>

            <button
              type="button"
              className="btn btn-secondary"
              disabled={!eventData || busy}
              onClick={handlePrint}
            >
              <Printer size={14} aria-hidden="true" />
              {lang === "hi" ? t(lang, "toolbar.print") : "Print"}
            </button>
          </div>
        </section>

        {/* Calm Secondary Utility Bar (U1–U8) */}
        <section className="utility-bar" aria-label="Workspace tools">
          <div className="utility-group">
            <button type="button" className="util-btn" disabled={busy || !eventData} onClick={() => setWizardOpen(true)}>
              <Wand2 size={13} aria-hidden="true" />
              {t(lang, "wizard.title")}
            </button>
            <button type="button" className="util-btn" disabled={busy || !eventData} onClick={() => setImportOpen(true)}>
              <FileSpreadsheet size={13} aria-hidden="true" />
              {t(lang, "actions.importCsv")}
            </button>
            <button type="button" className="util-btn" disabled={busy || !eventData} onClick={() => setManagerOpen(true)}>
              <Users size={13} aria-hidden="true" />
              {t(lang, "actions.addGuests")} &amp; {t(lang, "actions.keepApart")}
            </button>
          </div>

          <div className="utility-group">
            <button type="button" className="util-btn" disabled={!canUndo || busy} onClick={handleUndo}>
              <Undo2 size={13} aria-hidden="true" />
              {t(lang, "actions.undo")}
            </button>
            <button type="button" className="util-btn" disabled={!canRedo || busy} onClick={handleRedo}>
              <Redo2 size={13} aria-hidden="true" />
              {t(lang, "actions.redo")}
            </button>
            <button
              type="button"
              className="util-btn"
              disabled={busy || !eventData || !activePlan}
              onClick={handleReSolveAroundLocked}
            >
              <Lock size={13} aria-hidden="true" />
              {t(lang, "actions.reSolveLocked")}
            </button>
          </div>

          <div className="utility-group">
            <button
              type="button"
              className="util-btn"
              disabled={!eventData || !activePlan}
              onClick={() => setPlaceCardsOpen(true)}
            >
              <Printer size={13} aria-hidden="true" />
              {t(lang, "toolbar.placeCards")}
            </button>
            <button
              type="button"
              className="util-btn"
              title="Copy seating summary for WhatsApp"
              disabled={!eventData}
              onClick={() => void handleCopySummary()}
            >
              <ClipboardCopy size={13} aria-hidden="true" />
              {lang === "hi" ? t(lang, "toolbar.copyWhatsApp") : "Copy summary (WhatsApp)"}
            </button>
            <button type="button" className="util-btn" disabled={!eventData} onClick={() => void handleCopyShareLink()}>
              <Link2 size={13} aria-hidden="true" />
              {t(lang, "actions.shareLink")}
            </button>
            <button
              type="button"
              className="util-btn util-btn--story"
              disabled={busy}
              onClick={() => {
                setStoryStepIdx(0);
                storyActionRanRef.current = -1;
                setStoryPaused(false);
                setStoryActive(true);
              }}
            >
              <Play size={13} aria-hidden="true" />
              {t(lang, "actions.playDemoStory")}
            </button>
            <button
              type="button"
              className="util-btn"
              aria-pressed={awsPanelOpen}
              onClick={() => setAwsPanelOpen((v) => !v)}
            >
              <Cloud size={13} aria-hidden="true" />
              {t(lang, "win.awsPanelToggle")}
            </button>
            <button
              type="button"
              className="util-btn"
              aria-pressed={comparePanelOpen}
              disabled={!eventData || !activePlan}
              onClick={() => setComparePanelOpen((v) => !v)}
            >
              <BarChart3 size={13} aria-hidden="true" />
              {t(lang, "win.compareToggle")}
            </button>
            <button
              type="button"
              className="util-btn"
              aria-pressed={useCeremonyNames}
              onClick={() => setUseCeremonyNames((v) => !v)}
            >
              <Tag size={13} aria-hidden="true" />
              {t(lang, "win.ceremonyToggle")}
            </button>
            <button
              type="button"
              className="util-btn"
              aria-haspopup="dialog"
              onClick={() => setShortcutsOpen(true)}
            >
              <Keyboard size={13} aria-hidden="true" />
              {t(lang, "win.shortcutsToggle")}
            </button>
            <button
              type="button"
              className="util-btn"
              onClick={() => {
                setTourStep(0);
                setTourOpen(true);
              }}
            >
              <HelpCircle size={13} aria-hidden="true" />
              {t(lang, "actions.takeTour")}
            </button>
            <button
              type="button"
              className="util-btn"
              disabled={busy}
              onClick={() => setConfirmKind("reset")}
            >
              <RotateCcw size={13} aria-hidden="true" />
              {t(lang, "actions.reset")}
            </button>
          </div>
        </section>

        {/* W2 & W3 lazy-loaded Winning Layer diagnostic panels */}
        {(awsPanelOpen || (comparePanelOpen && eventData && activePlan)) && (
          <Suspense fallback={null}>
            {awsPanelOpen && (
              <AwsPanel
                lang={lang}
                timings={lastTimings}
                awsMeta={lastAwsMeta}
                executionArn={lastExecutionArn}
                lastElapsedSec={lastElapsedSec}
                healthLatencyMs={healthState.latencyMs}
                isOfflineSample={isOfflineSample}
                onClose={() => setAwsPanelOpen(false)}
              />
            )}
            {comparePanelOpen && eventData && activePlan && (
              <ComparePanel
                lang={lang}
                guests={eventData.guests}
                tables={eventData.tables}
                solverAssignment={activeAssignment}
                frozenIds={frozenIds}
                onClose={() => setComparePanelOpen(false)}
              />
            )}
          </Suspense>
        )}

        {/* Plain-language Summary Card once solved (U2) */}
        {activePlan && (
          <section
            key={solvePulse > 0 ? `summary-${solvePulse}` : "summary-base"}
            className={`summary-card fade-in ${
              activePlan.hard_violations === 0 ? "summary-card--ok" : "summary-card--warn"
            } ${solvePulse > 0 && activePlan.hard_violations === 0 ? "summary-card--pulse" : ""}`}
            aria-label="Seating plan summary"
          >
            <div className="summary-main tabular">
              {activePlan.hard_violations === 0 ? (
                <CheckCircle2 size={18} color="#1E523F" aria-hidden="true" style={{ flexShrink: 0 }} />
              ) : (
                <AlertTriangle size={18} color="#5C1A2A" aria-hidden="true" style={{ flexShrink: 0 }} />
              )}
              <span>
                {derivedStats.seatedGuests < derivedStats.totalGuests
                  ? lang === "hi"
                    ? `${derivedStats.totalGuests} में से ${derivedStats.seatedGuests} मेहमान बैठे हैं। ${activePlan.hard_violations} नियम टूटे। दोबारा बैठाने के लिए हल करें।`
                    : `${derivedStats.seatedGuests} of ${derivedStats.totalGuests} guests seated (${derivedStats.totalGuests - derivedStats.seatedGuests} waiting — click Solve Seating). ${activePlan.hard_violations} rules broken.`
                  : t(lang, "summary.line", {
                      total: derivedStats.totalGuests,
                      broken: activePlan.hard_violations,
                      warmElders: derivedStats.eldersWarm,
                      wcOk: derivedStats.wcOk,
                    })}
              </span>
            </div>
            <div className="summary-chips">
              <span className={`pill tabular ${activePlan.hard_violations === 0 ? "pill-sage" : "pill-maroon"}`}>
                {activePlan.hard_violations === 0
                  ? t(lang, "summary.zeroRulesBroken")
                  : t(lang, "summary.rulesBrokenCount", { count: activePlan.hard_violations })}
              </span>
              <span className="pill pill-warm tabular">
                <Flame size={11} aria-hidden="true" />
                {derivedStats.eldersWarm}/{derivedStats.totalElders} {t(lang, "table.zoneWarm")}
              </span>
              <span className="pill pill-draughty tabular">
                <Accessibility size={11} aria-hidden="true" />
                {derivedStats.wcOk}/{derivedStats.wheelchairCount} WC
              </span>
              {frozenIds.size > 0 && (
                <span className="pill pill-neutral tabular">
                  <Lock size={11} aria-hidden="true" />
                  {t(lang, "summary.lockedCount", { count: frozenIds.size })}
                </span>
              )}
            </div>
          </section>
        )}

        {/* Move mode notice banner (U4) */}
        {moveModeGuestId && guestsById[moveModeGuestId] && (
          <div className="move-mode-bar fade-in" role="status" aria-live="polite">
            <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
              <Move size={15} aria-hidden="true" />
              Click any table circle to move <strong>{guestsById[moveModeGuestId].name}</strong> (or press Esc to cancel).
            </span>
            <button type="button" className="btn btn-secondary" onClick={() => setMoveModeGuestId(null)}>
              Cancel move
            </button>
          </div>
        )}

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
                  placeholder={t(lang, "guest.searchPlaceholder")}
                  value={searchQuery}
                  disabled={busy}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Escape" && searchQuery) setSearchQuery("");
                    else if (e.key === "Enter" && searchMatches.length > 0) {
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
                    ? t(lang, "guest.noResults")
                    : searchTotalMatches > searchMatches.length
                      ? `Showing ${searchMatches.length} of ${searchTotalMatches} matches`
                      : `${searchTotalMatches} match${searchTotalMatches === 1 ? "" : "es"}`}
                </span>
              )}
            </div>

            {searchQuery.trim() &&
              (searchMatches.length === 0 ? (
                <div className="search-empty">{t(lang, "guest.noResults")}</div>
              ) : (
                <div className="search-results-grid" role="list" aria-label="Search matches">
                  {searchMatches.map((g) => {
                    const tid = activeAssignment[g.id];
                    const tb = tid ? tablesById[tid] : undefined;
                    return (
                      <button
                        key={g.id}
                        type="button"
                        role="listitem"
                        className={`search-match-btn ${selectedGuestId === g.id ? "is-selected" : ""}`}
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
                                tb?.zone === "warm"
                                  ? "pill-warm"
                                  : tb?.zone === "draughty"
                                    ? "pill-draughty"
                                    : "pill-neutral"
                              }`}
                            >
                              {tb && <ZoneIcon zone={tb.zone} size={11} />}
                              {tid}
                            </span>
                          )}
                        </div>
                      </button>
                    );
                  })}
                </div>
              ))}
          </section>
        )}

        {/* Animated multi-step live solve / repair progress (U6) */}
        {(loadingSolve || loadingRepair) && (
          <div className="solve-progress-bar fade-in" role="status" aria-live="polite">
            <div className="solve-progress-left">
              <Loader2 size={16} className="spinner" aria-hidden="true" />
              <div className="solve-steps">
                {solveStepLabels.map((lbl, idx) => (
                  <span
                    key={lbl}
                    className={`solve-step-pill ${
                      idx === solvePhaseIdx ? "is-active" : idx < solvePhaseIdx ? "is-done" : ""
                    }`}
                  >
                    {idx + 1}. {lbl}
                  </span>
                ))}
              </div>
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
              <button type="button" className="btn btn-secondary" disabled={busy} onClick={handleRetryFailed}>
                {retryLabel}
              </button>
              <button
                type="button"
                className="btn btn-primary"
                disabled={loadingOffline}
                onClick={() => void handleLoadOfflineSample()}
              >
                {loadingOffline ? <Loader2 size={14} className="spinner" aria-hidden="true" /> : null}
                {t(lang, "win.loadOfflineSample")}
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
              {lang === "hi" ? t(lang, "kpi.totalGuests") : "Total Guests"}
            </span>
            <div className="kpi-value-row">
              <span className="kpi-value tabular">{eventData ? derivedStats.totalGuests : "—"}</span>
              {derivedStats.lateCount > 0 && (
                <span className="pill pill-marigold tabular">+{derivedStats.lateCount} late</span>
              )}
            </div>
            <span className="kpi-sub tabular">
              {eventData
                ? `${derivedStats.totalSeatEquiv}/${derivedStats.totalSeats} ${lang === "hi" ? t(lang, "kpi.seatsUsed") : "seats used"} (${derivedStats.wheelchairCount} WC)`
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
            <span className="kpi-label">
              {lang === "hi" ? t(lang, "kpi.rulesBroken") : "Hard Violations"}
            </span>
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
            <span className="kpi-sub">{t(lang, "summary.rulesBroken")}</span>
          </div>

          <div className="kpi-card kpi-card--terracotta">
            <span className="kpi-label">
              <Flame size={12} aria-hidden="true" />
              {lang === "hi" ? t(lang, "kpi.warmElders") : "Warm-Zone Elders"}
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
              {lang === "hi" ? t(lang, "kpi.lockedCards") : "Frozen Cards"}
            </span>
            <div className="kpi-value-row">
              <span className="kpi-value tabular">{frozenIds.size}</span>
              {activeDiff && activeDiff.frozen_moved_count === 0 && frozenIds.size > 0 && (
                <span className="pill pill-sage">0 moved</span>
              )}
            </div>
            <span className="kpi-sub">
              {lang === "hi" ? t(lang, "kpi.clickToLock") : t(lang, "guest.locked")}
            </span>
          </div>

          <div className="kpi-card">
            <span className="kpi-label">
              {lang === "hi" ? t(lang, "kpi.solveTime") : "Solve Time"}
            </span>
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
                ? `Seed #${activePlan.seed} · ${activePlan.iterations.toLocaleString()} steps`
                : "5 layouts parallel"}
            </span>
          </div>

          {activeDiff && (
            <div className="kpi-card kpi-card--marigold">
              <span className="kpi-label">
                {lang === "hi" ? t(lang, "kpi.movedGuests") : "Moved Guests"}
              </span>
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
          <section className="flavor-bar" data-tour="plans" role="tablist" aria-label="Optimization flavor">
            {FLAVOR_ORDER.map((fl) => {
              const p = plans[fl];
              const isSelected = activeFlavor === fl;
              const isBest = bestFlavor === fl;
              const movedCount = p?.diff?.moved_count;
              const eldersAtWarm = flavorWarmCounts[fl];
              const desc =
                fl === "comfort"
                  ? t(lang, "flavors.comfort")
                  : fl === "family"
                    ? t(lang, "flavors.family")
                    : t(lang, "flavors.fewestChanges");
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
                    <span className="flavor-tab-name">{flavorLabel(fl)}</span>
                    {isBest && <span className="flavor-best-badge">Recommended</span>}
                  </div>
                  <div className="flavor-tab-stat tabular">
                    {p ? (
                      <>
                        {desc} ·{" "}
                        {p.hard_violations > 0
                          ? `${p.hard_violations} ${t(lang, "summary.rulesBroken")}`
                          : typeof movedCount === "number"
                            ? `${movedCount} moved`
                            : fl === "family"
                              ? `split ${p.cost.family_split.toFixed(0)}`
                              : `${eldersAtWarm}/${derivedStats.totalElders} warm`}
                      </>
                    ) : (
                      desc
                    )}
                  </div>
                </button>
              );
            })}
          </section>
        )}

        {/* Main Split Grid */}
        <div className={`workspace-grid ${hasSheetSelection ? "inspector-sheet-open" : ""}`}>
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
                onMoveGuest={activePlan ? handleMoveGuest : undefined}
                moveModeGuestId={moveModeGuestId}
                onCancelMoveMode={() => setMoveModeGuestId(null)}
              />
            ) : (
              <div className="hall-loading" role="status" aria-live="polite">
                {loadingSeed ? (
                  <>
                    <Loader2 size={28} className="spinner" color="#5C1A2A" aria-hidden="true" />
                    <div>{t(lang, "progress.loadingDemo")}</div>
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

          {/* Mobile bottom-sheet backdrop */}
          {hasSheetSelection && (
            <div
              className="sheet-backdrop"
              aria-hidden="true"
              onClick={() => {
                setSelectedGuestId(null);
                setHighlightTableId(null);
              }}
            />
          )}

          <aside className="inspector-rail inspector-sheet-panel" data-tour="why-here" aria-label="Plan inspector">
            <div className="sheet-handle" aria-hidden="true" />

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
                {activePlan && (
                  <div className="move-action-strip">
                    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        style={{ flex: 1 }}
                        disabled={frozenIds.has(selectedGuest.id)}
                        onClick={() => setMoveModeGuestId(selectedGuest.id)}
                      >
                        <Move size={14} aria-hidden="true" />
                        {lang === "hi"
                          ? t(lang, "why.moveBtn")
                          : `Move ${selectedGuest.name.split(" ")[0]} to another table`}
                      </button>
                      <HelpTooltip
                        label="How moving works"
                        text="Click this button then tap any table circle, or drag a guest dot directly on the map. We check every rule instantly."
                      />
                    </div>
                    {moveWarnings.length > 0 && (
                      <div className="move-warn-box" role="alert">
                        <AlertTriangle size={14} aria-hidden="true" style={{ flexShrink: 0, marginTop: 2 }} />
                        <div>{moveWarnings.join(" ")}</div>
                      </div>
                    )}
                  </div>
                )}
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

            {/* Table Inspector */}
            {!selectedGuest && selectedTable && (
              <div className="surface-card inspector-card fade-in" aria-live="polite">
                <div className="inspector-card-header">
                  <h3>
                    {formatTableDisplay(selectedTable, useCeremonyNames)}
                    {lang === "hi" ? ` · ${t(lang, "table.title")}` : ""}
                  </h3>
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
                    {selectedTable.zone === "warm"
                      ? t(lang, "table.zoneWarm")
                      : selectedTable.zone === "draughty"
                        ? t(lang, "table.zoneDraughty")
                        : t(lang, "table.zoneNeutral")}{" "}
                    ({selectedTable.warmth.toFixed(2)})
                  </span>
                  {selectedTable.accessible && (
                    <span className="pill pill-sage">{t(lang, "table.accessible")}</span>
                  )}
                  {selectedTableStats.isReserve && (
                    <span className="pill pill-marigold">{t(lang, "table.reserve")}</span>
                  )}
                </div>

                <div className="table-metrics-grid">
                  <div className="table-metric-box">
                    <div className="table-metric-label">Seat Load</div>
                    <div className="table-metric-val tabular">
                      {t(lang, "table.seatsUsed", {
                        used: selectedTableStats.seatLoad,
                        cap: selectedTable.capacity,
                      })}
                    </div>
                  </div>
                  <div className="table-metric-box">
                    <div className="table-metric-label">Occupants</div>
                    <div className="table-metric-val tabular">
                      {selectedTableGuests.length} ({selectedTableStats.elderCount} elder)
                    </div>
                  </div>
                </div>

                {selectedTableGuests.length === 0 ? (
                  <p className="welcome-text" style={{ marginBottom: 0 }}>
                    {t(lang, "table.empty")}
                  </p>
                ) : (
                  <div
                    className="table-guest-grid"
                    role="list"
                    aria-label={t(lang, "table.guestsAt", { table: selectedTable.id })}
                  >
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
                          {isElderGuest(g) && <span className="pill pill-warm">Elder</span>}
                          {g.wheelchair && <span className="pill pill-draughty">WC</span>}
                          {frozenIds.has(g.id) && (
                            <span className="pill pill-maroon">
                              <Lock size={10} aria-hidden="true" />
                              Locked
                            </span>
                          )}
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Pre-solve welcome card OR post-solve breakdown & quick checks */}
            {!activePlan && !conflict && !selectedTable && (
              <div className="surface-card inspector-card welcome-card">
                <div className="inspector-card-header">
                  <h3>
                    {scenario === "heater_off"
                      ? "Heaters Offline — Expect Conflict"
                      : "Ready to Optimize"}
                  </h3>
                </div>
                <p className="welcome-text">
                  {scenario === "heater_off"
                    ? `Both patio heaters are switched OFF, exposing all ${eventData?.tables.length ?? 42} tables to door and window draughts. Click Solve Seating to see exact numbers and ranked fixes.`
                    : `The winter marquee is set with ${eventData?.tables.length ?? 42} tables, ${derivedStats.totalElders} elders, ${derivedStats.wheelchairCount} wheelchair guests, and two patio heaters.`}
                </p>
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
                      style={{ marginTop: 14, paddingTop: 11, borderTop: "1px solid var(--border)" }}
                    >
                      Quick Checks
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

        {/* W4 collapsible "Why this matters" card below hall */}
        <section
          className="impact-strip"
          aria-label={lang === "hi" ? "प्रभाव और जज लिंक" : "Impact and judge links"}
        >
          <button
            type="button"
            className="util-btn"
            aria-expanded={impactOpen}
            onClick={() => setImpactOpen((v) => !v)}
          >
            <HeartHandshake size={14} aria-hidden="true" />
            {t(lang, "win.impactToggle")}
          </button>
          <a href="#judge" className="util-btn" style={{ textDecoration: "none" }}>
            <Sparkles size={14} aria-hidden="true" />
            {t(lang, "win.forJudges")}
          </a>
        </section>
        {impactOpen && (
          <Suspense fallback={null}>
            <ImpactCard lang={lang} onClose={() => setImpactOpen(false)} />
          </Suspense>
        )}

        {/* Print-only per-table place cards (U5) */}
        {eventData && activePlan && (
          <section className="print-roster" aria-hidden="true">
            <h2>
              Table Place Cards — {eventData.name} ({flavorLabel(activeFlavor)}
              {version ? `, v${version}` : ""})
            </h2>
            <div className="print-roster-grid">
              {eventData.tables.map((tb) => {
                const seated = guestsByTable.get(tb.id) ?? [];
                return (
                  <div key={tb.id} className="print-table-box">
                    <div className="print-table-head">
                      <span>
                        {formatTableDisplay(tb, useCeremonyNames)} · {tb.zone}
                        {tb.accessible ? " · Wheelchair Aisle" : ""}
                      </span>
                      <span>
                        {seated.length}/{tb.capacity}
                      </span>
                    </div>
                    {seated.length === 0 ? (
                      <div>Empty</div>
                    ) : (
                      <ol className="print-guest-list">
                        {seated.map((g) => (
                          <li key={g.id}>
                            {g.name} ({g.diet ?? "veg"}
                            {isElderGuest(g) ? ", Elder" : ""}
                            {g.wheelchair ? ", WC" : ""}
                            {frozenIds.has(g.id) ? ", Locked" : ""})
                          </li>
                        ))}
                      </ol>
                    )}
                  </div>
                );
              })}
            </div>
          </section>
        )}
          </>
        )}
      </main>

      <footer className="app-footer">
        <span className="aws-footer-badge">
          Built on AWS: Amplify · Step Functions · Lambda · DynamoDB · ap-south-1
        </span>
        <span className="tabular">
          {eventData ? `Event: ${eventData.event_id}` : ""}
          {version ? ` · Plan v${version}` : ""}
        </span>
      </footer>

      {/* Lazy-loaded modals & overlays */}
      <Suspense fallback={null}>
        {welcomeModalOpen && (
          <WelcomeScreen
            open={welcomeModalOpen}
            lang={lang}
            busy={busy}
            onTryDemo={() => {
              setWelcomeModalOpen(false);
              setWelcomeBannerDismissed(true);
              void handleLoadScenario("baseline", true);
            }}
            onStartCustom={() => {
              setWelcomeModalOpen(false);
              setWizardOpen(true);
            }}
            onDismiss={() => setWelcomeModalOpen(false)}
          />
        )}

        {wizardOpen && eventData && (
          <SetupWizard
            open={wizardOpen}
            lang={lang}
            initialGuests={eventData.guests}
            initialTables={eventData.tables}
            initialVenue={eventData.venue}
            busy={loadingCustom || loadingSolve}
            onClose={() => setWizardOpen(false)}
            onOpenImport={() => setImportOpen(true)}
            onOpenGuestManager={() => setManagerOpen(true)}
            onFinishAndSolve={(payload) =>
              void handleSaveCustomEvent(
                { name: eventData.name || "My Shaadi Hall", ...payload },
                true,
              )
            }
          />
        )}

        {importOpen && (
          <GuestImportModal
            open={importOpen}
            lang={lang}
            existingGuests={eventData?.guests ?? []}
            onClose={() => setImportOpen(false)}
            onImport={handleImportGuests}
          />
        )}

        {managerOpen && (
          <GuestManagerModal
            open={managerOpen}
            lang={lang}
            guests={eventData?.guests ?? []}
            onClose={() => setManagerOpen(false)}
            onAddGuest={handleAddGuest}
            onUpdateGuest={handleUpdateGuest}
            onDeleteGuest={handleDeleteGuest}
            onToggleKeepApart={handleToggleKeepApart}
          />
        )}

        {modalOpen && (
          <LateRsvpModal
            open={modalOpen}
            onClose={() => setModalOpen(false)}
            onSubmit={handleRepairSubmit}
            lateDemoGuests={eventData?.late_rsvp_demo ?? []}
            frozenCount={frozenIds.size}
            loading={loadingRepair}
            lang={lang}
            existingGuests={eventData?.guests}
            tables={eventData?.tables}
            assignment={activeAssignment}
            frozenIds={frozenIds}
          />
        )}

        {placeCardsOpen && eventData && (
          <PlaceCardsPreviewModal
            open={placeCardsOpen}
            lang={lang}
            tables={eventData.tables}
            guests={eventData.guests}
            assignment={activeAssignment}
            eventName={eventData.name}
            useCeremonyNames={useCeremonyNames}
            onClose={() => setPlaceCardsOpen(false)}
            onPrint={() => {
              setPlaceCardsOpen(false);
              window.setTimeout(() => handlePrint(), 120);
            }}
          />
        )}

        {shortcutsOpen && (
          <ShortcutsModal
            open={shortcutsOpen}
            lang={lang}
            onClose={() => setShortcutsOpen(false)}
          />
        )}

        {confirmKind !== null && (
          <ConfirmDialog
            open={confirmKind !== null}
            lang={lang}
            title={t(lang, confirmKind === "clearGuests" ? "confirm.clearGuestsTitle" : "confirm.resetTitle")}
            message={t(lang, confirmKind === "clearGuests" ? "confirm.clearGuestsMsg" : "confirm.resetMsg")}
            confirmLabel={t(lang, confirmKind === "clearGuests" ? "confirm.clearGuestsConfirm" : "confirm.resetConfirm")}
            cancelLabel={t(lang, "actions.cancel")}
            destructive
            onCancel={() => setConfirmKind(null)}
            onConfirm={() => {
              const kind = confirmKind;
              setConfirmKind(null);
              if (kind === "reset") {
                setEventIdInUrl(null);
                setWelcomeBannerDismissed(false);
                void handleLoadScenario("baseline", false);
                pushToast(t(lang, "toast.planReset"), "info");
              } else if (kind === "clearGuests") {
                mutateGuestsLocally(() => []);
                setPlans({});
                setFeasible(null);
              }
            }}
          />
        )}

        {tourOpen && (
          <GuidedTour
            open={tourOpen}
            lang={lang}
            step={tourStep}
            onStepChange={setTourStep}
            onClose={() => setTourOpen(false)}
          />
        )}

        {storyActive && (
          <DemoStoryBar
            active={storyActive}
            paused={storyPaused}
            stepIndex={storyStepIdx}
            totalSteps={DEMO_STORY_STEPS.length}
            caption={t(lang, DEMO_STORY_STEPS[storyStepIdx].captionKey)}
            lang={lang}
            onTogglePause={() => setStoryPaused((p) => !p)}
            onPrev={() => {
              const prev = Math.max(0, storyStepIdx - 1);
              storyActionRanRef.current = -1;
              setStoryStepIdx(prev);
            }}
            onNext={() => {
              if (storyStepIdx >= DEMO_STORY_STEPS.length - 1) {
                setStoryActive(false);
                setStoryStepIdx(0);
                storyActionRanRef.current = -1;
              } else {
                storyActionRanRef.current = -1;
                setStoryStepIdx((s) => s + 1);
              }
            }}
            onSkip={() => {
              setStoryActive(false);
              setStoryStepIdx(0);
              storyActionRanRef.current = -1;
            }}
          />
        )}
      </Suspense>

      <ToastHost toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}
