import "./setup";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { AwsPanel } from "../components/AwsPanel";
import { ComparePanel } from "../components/ComparePanel";
import { ImpactCard } from "../components/ImpactCard";
import { JudgePage } from "../components/JudgePage";
import { NotFoundView } from "../components/NotFoundView";
import { ShortcutsModal } from "../components/ShortcutsModal";
import { DICTS } from "../i18n";
import type { ConflictReport, EventResponse, Guest, PlanResult, RippleDiff, Table } from "../types";
import { CEREMONY_NAMES, formatTableDisplay, getCeremonyName } from "../utils/ceremonyNames";
import { AWS_PRICING_AP_SOUTH_1, estimateSolveCost } from "../utils/costEstimate";
import {
  buildNaiveAssignment,
  compareWithNaive,
  computeSeatingMetrics,
} from "../utils/naiveBaseline";

const TABLES: Table[] = [
  {
    id: "T01",
    x: 2,
    y: 2,
    capacity: 6,
    accessible: false,
    near_aisle: false,
    warmth: -1.5,
    zone: "draughty",
    label: "T01",
  },
  {
    id: "T02",
    x: 6,
    y: 2,
    capacity: 1,
    accessible: false,
    near_aisle: false,
    warmth: 0,
    zone: "neutral",
    label: "T02",
  },
  {
    id: "T03",
    x: 12,
    y: 8,
    capacity: 10,
    accessible: true,
    near_aisle: true,
    warmth: 1.4,
    zone: "warm",
    label: "T03",
  },
  {
    id: "T04",
    x: 16,
    y: 8,
    capacity: 10,
    accessible: true,
    near_aisle: true,
    warmth: 0.2,
    zone: "neutral",
    label: "T04",
  },
];

// Ordered so sequential naive placement triggers draughty elder, feud, WC inaccessible, minor solo, and split family.
const SYNTHETIC_GUESTS: Guest[] = [
  { id: "G1", name: "Dadi Sharma", family_id: "F_A", age: 76, is_elder: true, side: "groom", diet: "veg", feud_ids: [] },
  { id: "G2", name: "Ramesh Chacha", family_id: "F_A", age: 55, side: "groom", diet: "veg", feud_ids: ["G3"] },
  { id: "G3", name: "Suresh Mama", family_id: "F_B", age: 52, side: "bride", diet: "veg", feud_ids: ["G2"] },
  { id: "G4", name: "Asha Bua", family_id: "F_C", age: 48, wheelchair: true, side: "groom", diet: "jain", feud_ids: [] },
  { id: "G6", name: "Neha Mom", family_id: "F_D", age: 38, side: "bride", diet: "veg", feud_ids: [] },
  { id: "G5", name: "Aarav Kid", family_id: "F_D", age: 10, is_minor: true, side: "bride", diet: "veg", feud_ids: [] },
];

const SOLVER_ASSIGNMENT: Record<string, string> = {
  G1: "T03",
  G2: "T03",
  G3: "T04",
  G4: "T03",
  G5: "T04",
  G6: "T04",
};

const SYNTHETIC_EVENT: EventResponse = {
  event_id: "demo-baseline",
  name: "Test Winter Shaadi",
  scenario: "baseline",
  venue: {
    name: "Test Hall",
    width_m: 24,
    height_m: 18,
    aisle_x_min: 10.5,
    aisle_x_max: 13.5,
    fixtures: [{ id: "H1", type: "heater", x: 12, y: 8, enabled: true, label: "Heater 1" }],
  },
  tables: TABLES,
  guests: SYNTHETIC_GUESTS,
  warmth_grid: null,
  late_rsvp_demo: [],
  latest_version: 1,
};

const SOLVER_PLAN: PlanResult = {
  flavor: "comfort",
  flavor_label: "Comfort-first",
  seed: 101,
  assignment: SOLVER_ASSIGNMENT,
  cost: {
    hard_cost: 0,
    soft_cost: 2,
    elder_warmth: 0,
    family_split: 0,
    friend_split: 0,
    side_imbalance: 2,
    diet_split: 0,
    move_penalty: 0,
    total_cost: 2,
  },
  hard_violations: 0,
  violations: [],
  reasons: {},
  iterations: 100,
  elapsed_sec: 0.12,
};

describe("Phase 4 utilities", () => {
  it("naiveBaseline produces real rule violations and side-by-side solver comparison metrics", () => {
    const naive = buildNaiveAssignment(SYNTHETIC_GUESTS, TABLES);
    expect(naive.G1).toBe("T01");
    expect(naive.G2).toBe("T01");
    expect(naive.G3).toBe("T01");
    expect(naive.G4).toBe("T01");
    expect(naive.G6).toBe("T01"); // seat 6 fills T01 (1+1+1+2+1=6)
    expect(naive.G5).toBe("T02"); // minor alone at 1-seat T02, splitting F_D

    const naiveMetrics = computeSeatingMetrics(SYNTHETIC_GUESTS, TABLES, naive);
    expect(naiveMetrics.eldersDraughty).toBe(1);
    expect(naiveMetrics.feuds).toBe(1);
    expect(naiveMetrics.wcMisplacements).toBe(1);
    expect(naiveMetrics.minorsWithoutGuardian).toBe(1);
    expect(naiveMetrics.familiesSplit).toBe(1);
    expect(naiveMetrics.rulesBroken).toBe(4);
    expect(naiveMetrics.eldersWarm).toBe(0);

    const comparison = compareWithNaive(SYNTHETIC_GUESTS, TABLES, SOLVER_ASSIGNMENT);
    expect(comparison.naive.rulesBroken).toBeGreaterThan(0);
    expect(comparison.solver.rulesBroken).toBe(0);
    expect(comparison.solver.eldersDraughty).toBe(0);
    expect(comparison.solver.eldersWarm).toBe(1);
    expect(comparison.solver.feuds).toBe(0);
    expect(comparison.solver.wcMisplacements).toBe(0);
    expect(comparison.solver.minorsWithoutGuardian).toBe(0);
    expect(comparison.solver.familiesSplit).toBe(0);
  });

  it("costEstimate uses verified ap-south-1 pricing constants and labels output as estimate", () => {
    expect(AWS_PRICING_AP_SOUTH_1).toEqual({
      region: "ap-south-1",
      lambdaRequestPer1M: 0.2,
      lambdaGbSec: 0.0000166667,
      sfnExpressRequestPer1M: 1.0,
      sfnExpressGbSec: 0.00001667,
      httpApiPer1M: 1.0,
      ddbWruPer1M: 0.71,
      ddbRruPer1M: 0.1425,
    });

    const est = estimateSolveCost({
      solveSeeds: 5,
      solveMemoryMb: 1769,
      solveDurationSec: 2.0,
      apiMemoryMb: 512,
      apiDurationSec: 2.4,
      sfnMemoryMb: 64,
      sfnDurationSec: 2.2,
      ddbWru: 4,
      ddbRru: 4,
    });

    expect(est.label).toBe("estimate");
    expect(est.region).toBe("ap-south-1");
    expect(est.items).toHaveLength(4);
    expect(est.formulaSummary.toLowerCase()).toContain("estimate");
    expect(est.formulaSummary).toContain("ap-south-1");

    const sum = est.items.reduce((acc, item) => acc + item.usd, 0);
    expect(est.totalPerSolveUsd).toBeCloseTo(sum, 12);
    expect(est.totalPer100SolvesUsd).toBeCloseTo(est.totalPerSolveUsd * 100, 12);
    expect(est.totalPerSolveUsd).toBeGreaterThan(0);
  });

  it("ceremonyNames formats T01..T42 with wedding ceremony labels and toggles cleanly", () => {
    expect(CEREMONY_NAMES).toHaveLength(42);
    expect(getCeremonyName("T01")).toBe("Haldi");
    expect(getCeremonyName("T02")).toBe("Mehendi");
    expect(getCeremonyName("T41")).toBe("Shubh");
    expect(getCeremonyName("T42")).toBe("Mangal");
    expect(getCeremonyName("invalid")).toBeNull();

    expect(formatTableDisplay({ id: "T01", label: "T01" }, false)).toBe("T01");
    expect(formatTableDisplay({ id: "T01", label: "T01" }, true)).toBe("T01 · Haldi");
    expect(formatTableDisplay({ id: "T41", label: "T41 (Reserve)" }, true)).toBe("T41 · Shubh");
    expect(formatTableDisplay({ id: "T01", label: "T01 · Haldi" }, true)).toBe("T01 · Haldi");
    expect(formatTableDisplay({ id: "CUSTOM", label: "Head Table" }, true)).toBe("Head Table");
  });

  it("DICTS.en and DICTS.hi maintain 100% key parity including all 13 win.* keys", () => {
    const enKeys = Object.keys(DICTS.en).sort();
    const hiKeys = Object.keys(DICTS.hi).sort();
    expect(hiKeys).toEqual(enKeys);

    const winKeys = enKeys.filter((k) => k.startsWith("win."));
    expect(winKeys).toHaveLength(13);
    for (const key of enKeys) {
      expect(DICTS.en[key as keyof typeof DICTS.en].trim().length).toBeGreaterThan(0);
      expect(DICTS.hi[key as keyof typeof DICTS.hi].trim().length).toBeGreaterThan(0);
    }
  });
});

describe("Phase 4 components", () => {
  it("JudgePage renders 6 proofs, runs callbacks, shows measured numbers, and supports inspect/back", async () => {
    const user = userEvent.setup();
    const diff: RippleDiff = {
      added_guests: ["L1", "L2", "L3", "L4", "L5"],
      moved_guests: [
        { guest_id: "G1", name: "Dadi Sharma", from_table: "T03", to_table: "T04", is_new: false, reason: "Made room" },
        { guest_id: "G2", name: "Ramesh Chacha", from_table: "T03", to_table: "T04", is_new: false, reason: "Made room" },
        { guest_id: "G3", name: "Suresh Mama", from_table: "T04", to_table: "T03", is_new: false, reason: "Separated" },
        { guest_id: "G6", name: "Neha Mom", from_table: "T04", to_table: "T03", is_new: false, reason: "Balanced" },
      ],
      moved_count: 4,
      frozen_moved_count: 0,
      frozen_count: 1,
    };
    const conflict: ConflictReport = {
      feasible: false,
      hard_violations: 14,
      summary: "0 non-draughty seats for 14 elders",
      conflicts: [
        {
          kind: "elder_draughty",
          message: "Need 14 non-draughty seats, have 0",
          required: 14,
          available: 0,
          deficit: 14,
        },
      ],
      fixes: [
        {
          id: "turn_heaters_on",
          title: "Turn heaters on",
          action_type: "add_heater",
          description: "Enable H1 and H2",
          impact: "Adds 20+ warm seats",
          params: {},
        },
        {
          id: "move_doors",
          title: "Close doors",
          action_type: "relax_rule",
          description: "Reduce draught weight",
          impact: "Resolves cold seats",
          params: {},
        },
      ],
    };

    const onRunBaselineSolve = vi.fn(async () => ({
      event: SYNTHETIC_EVENT,
      plan: SOLVER_PLAN,
      elapsedSec: 0.44,
    }));
    const onRunLateRsvpProof = vi.fn(async () => ({ diff, hv: 0, elapsedSec: 0.08 }));
    const onRunConflictProof = vi.fn(async () => ({ conflict, elapsedSec: 0.03 }));
    const onInspectGuest = vi.fn();
    const onBackToHall = vi.fn();

    render(
      <JudgePage
        lang="en"
        eventData={SYNTHETIC_EVENT}
        activePlan={null}
        plans={{}}
        conflict={null}
        isOfflineSample={false}
        onRunBaselineSolve={onRunBaselineSolve}
        onRunLateRsvpProof={onRunLateRsvpProof}
        onRunConflictProof={onRunConflictProof}
        onInspectGuest={onInspectGuest}
        onBackToHall={onBackToHall}
      />,
    );

    expect(screen.getByText("1. Zero rules broken")).toBeInTheDocument();
    expect(screen.getByText("2. Feuding uncles apart")).toBeInTheDocument();
    expect(screen.getByText("3. Elders seated warm")).toBeInTheDocument();
    expect(screen.getByText("4. Wheelchairs accessible")).toBeInTheDocument();
    expect(screen.getByText("5. Late RSVP minimal ripple")).toBeInTheDocument();
    expect(screen.getByText("6. Conflict explainer")).toBeInTheDocument();
    expect(screen.getByText("0/6 passed")).toBeInTheDocument();

    const runButtons = screen.getAllByRole("button", { name: /^Run it$/i });
    expect(runButtons).toHaveLength(6);

    await user.click(screen.getByRole("button", { name: /Run all 6 proofs/i }));
    await waitFor(() => expect(screen.getByText("6/6 passed")).toBeInTheDocument());

    expect(onRunBaselineSolve).toHaveBeenCalledTimes(1);
    expect(onRunLateRsvpProof).toHaveBeenCalledTimes(1);
    expect(onRunConflictProof).toHaveBeenCalledTimes(1);
    expect(screen.getByText(/0 hard violations · 6 guests seated · 0\.44s/i)).toBeInTheDocument();
    expect(screen.getByText(/1\/1 rival pairs separated · 0 clashes/i)).toBeInTheDocument();
    expect(screen.getByText(/1\/1 warm · 0 draughty/i)).toBeInTheDocument();
    expect(screen.getByText(/1\/1 wheelchair guests at accessible aisle · 0 violations/i)).toBeInTheDocument();
    expect(screen.getByText(/\+5 added · 4 moved · 0 frozen moved · 0\.08s/i)).toBeInTheDocument();
    expect(screen.getByText(/14 conflicts found · 2 ranked fixes · 0\.03s/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Inspect rival/i }));
    expect(onInspectGuest).toHaveBeenCalledWith("G2");
    expect(onBackToHall).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: /Back to Seating Hall/i }));
    expect(onBackToHall).toHaveBeenCalledTimes(2);
  });

  it("AwsPanel renders SVG architecture diagram, measured stage timings, cost estimate, and console link", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const arn = "arn:aws:states:ap-south-1:123456789012:express:shaadi-wf:exec-1:abc";

    render(
      <AwsPanel
        lang="en"
        timings={{
          validate_ms: 12,
          solve_max_ms: 340,
          pick_best_ms: 5,
          save_ms: 18,
          total_ms: 375,
        }}
        awsMeta={{
          region: "ap-south-1",
          seeds: 5,
          solve_memory_mb: 1769,
          api_memory_mb: 512,
          execution_arn: arn,
        }}
        executionArn={arn}
        lastElapsedSec={0.38}
        healthLatencyMs={42}
        isOfflineSample={false}
        onClose={onClose}
      />,
    );

    const svg = screen.getByRole("img", { name: /AWS serverless pipeline/i });
    expect(svg).toBeInTheDocument();
    expect(within(svg).getByText("Amplify")).toBeInTheDocument();
    expect(within(svg).getByText("API Gateway")).toBeInTheDocument();
    expect(within(svg).getByText("API Lambda")).toBeInTheDocument();
    expect(within(svg).getByText("Step Functions")).toBeInTheDocument();
    expect(within(svg).getByText("DynamoDB")).toBeInTheDocument();

    expect(screen.getByText("Validate")).toBeInTheDocument();
    expect(screen.getByText("12 ms")).toBeInTheDocument();
    expect(screen.getByText("Solve max (×5 Map)")).toBeInTheDocument();
    expect(screen.getByText("340 ms")).toBeInTheDocument();
    expect(screen.getByText("PickBest")).toBeInTheDocument();
    expect(screen.getByText("DynamoDB Save")).toBeInTheDocument();

    expect(screen.getByText("estimate")).toBeInTheDocument();
    expect(screen.getByText(/Total per solve \(estimate\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Step Functions execution \(console link text\)/i)).toBeInTheDocument();
    const link = screen.getByRole("link", { name: arn });
    expect(link).toHaveAttribute("href", expect.stringContaining("ap-south-1.console.aws.amazon.com/states/home"));

    await user.click(screen.getByRole("button", { name: /Close AWS architecture panel/i }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("ComparePanel displays side-by-side naive vs solver table and grouped bar chart", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(
      <ComparePanel
        lang="en"
        guests={SYNTHETIC_GUESTS}
        tables={TABLES}
        solverAssignment={SOLVER_ASSIGNMENT}
        onClose={onClose}
      />,
    );

    expect(screen.getByRole("img", { name: /Grouped bar chart/i })).toBeInTheDocument();
    const table = screen.getByRole("table");
    const rows = within(table).getAllByRole("row");
    // header + 5 chart metrics + elders warm + feuds = 8
    expect(rows).toHaveLength(8);
    expect(within(rows[1]).getByText("Rules broken")).toBeInTheDocument();
    expect(within(rows[1]).getByText("4")).toBeInTheDocument();
    expect(within(rows[1]).getByText("0")).toBeInTheDocument();
    expect(within(table).getByText("Elders at warm tables")).toBeInTheDocument();
    expect(within(table).getByText("Feuds at same table")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Close comparison panel/i }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("ImpactCard shows 3 personas with zero fake statistics", () => {
    const { container } = render(<ImpactCard lang="en" />);
    const articles = container.querySelectorAll("article.impact-persona");
    expect(articles).toHaveLength(3);
    expect(screen.getByText(/Family hosting a winter wedding/i)).toBeInTheDocument();
    expect(screen.getByText(/Small-town wedding planner/i)).toBeInTheDocument();
    expect(screen.getByText(/Banquet hall & venue manager/i)).toBeInTheDocument();

    const text = container.textContent ?? "";
    expect(text).not.toMatch(/\d+\s*%/);
    expect(text).not.toMatch(/\d{2,}\+?\s*(weddings|customers|users|planners|families)/i);
    expect(text).not.toMatch(/\$\d/);
  });

  it("ShortcutsModal lists keyboard shortcuts, handles Escape close, and preserves Hindi wording", async () => {
    const onClose = vi.fn();
    const { rerender } = render(<ShortcutsModal open={false} lang="en" onClose={onClose} />);
    expect(screen.queryByRole("dialog")).toBeNull();

    rerender(<ShortcutsModal open={true} lang="en" onClose={onClose} />);
    const dialog = screen.getByRole("dialog", { name: /Keyboard shortcuts/i });
    expect(dialog).toBeInTheDocument();
    expect(within(dialog).getAllByText("Ctrl")).toHaveLength(2);
    expect(within(dialog).getByText("Shift")).toBeInTheDocument();
    expect(within(dialog).getByText("/")).toBeInTheDocument();
    expect(within(dialog).getByText("Esc")).toBeInTheDocument();
    expect(within(dialog).getByText("?")).toBeInTheDocument();
    expect(within(dialog).getByText(/Undo last manual guest move/i)).toBeInTheDocument();

    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);

    rerender(<ShortcutsModal open={true} lang="hi" onClose={onClose} />);
    expect(screen.getByText(/मूव मोड/i)).toBeInTheDocument();
    expect(screen.queryByText(/मूड मोव मोड/)).toBeNull();
  });

  it("NotFoundView renders 404 message and Back to Seating Hall action", async () => {
    const user = userEvent.setup();
    const onGoHome = vi.fn();
    render(<NotFoundView lang="en" routeHash="#nonexistent" onGoHome={onGoHome} />);

    expect(screen.getByText("404")).toBeInTheDocument();
    expect(screen.getByText(/#nonexistent/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Back to Seating Hall/i }));
    expect(onGoHome).toHaveBeenCalledTimes(1);
  });
});
