import "./setup";
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ConflictPanel } from "../components/ConflictPanel";
import { FloorPlan } from "../components/FloorPlan";
import { LateRsvpModal } from "../components/LateRsvpModal";
import { RippleDiffPanel } from "../components/RippleDiffPanel";
import { WhyHerePanel } from "../components/WhyHerePanel";
import type {
  ConflictReport,
  Guest,
  RippleDiff,
  Table,
  Venue,
  WarmthGrid,
} from "../types";

const SAMPLE_VENUE: Venue = {
  name: "Test Pavilion",
  width_m: 24,
  height_m: 18,
  aisle_x_min: 10.5,
  aisle_x_max: 13.5,
  fixtures: [
    { id: "H1", type: "heater", x: 12, y: 6, weight: 2.5, enabled: true, label: "Heater 1" },
    { id: "D1", type: "door", x: 0, y: 9, weight: 1.8, enabled: true, label: "Main Door" },
    { id: "W1", type: "window", x: 24, y: 3, weight: 1.2, enabled: true, label: "Window 1" },
  ],
};

const SAMPLE_TABLES: Table[] = [
  {
    id: "T01",
    x: 9,
    y: 6,
    capacity: 10,
    accessible: true,
    near_aisle: true,
    warmth: 0.92,
    zone: "warm",
    label: "Table 1",
  },
  {
    id: "T02",
    x: 15,
    y: 9,
    capacity: 10,
    accessible: false,
    near_aisle: false,
    warmth: 0.05,
    zone: "neutral",
    label: "Table 2",
  },
  {
    id: "T03",
    x: 2,
    y: 9,
    capacity: 10,
    accessible: false,
    near_aisle: false,
    warmth: -0.78,
    zone: "draughty",
    label: "T03 (Reserve)",
  },
];

const SAMPLE_GUESTS: Guest[] = [
  {
    id: "G001",
    name: "Dadi Sharma",
    family_id: "F01",
    age: 76,
    is_elder: true,
    wheelchair: false,
    is_minor: false,
    can_be_guardian: true,
    side: "bride",
    diet: "veg",
    relation_note: "Bride's grandmother",
    feud_ids: [],
  },
  {
    id: "G002",
    name: "Ramesh Chacha",
    family_id: "F02",
    age: 58,
    is_elder: false,
    wheelchair: true,
    is_minor: false,
    can_be_guardian: true,
    side: "groom",
    diet: "jain",
    relation_note: "Chacha",
    feud_ids: ["G003"],
  },
  {
    id: "G003",
    name: "Suresh Mama",
    family_id: "F03",
    age: 55,
    is_elder: false,
    wheelchair: false,
    is_minor: false,
    can_be_guardian: true,
    side: "bride",
    diet: "non_veg",
    relation_note: "Mama",
    feud_ids: ["G002"],
  },
  {
    id: "G004",
    name: "Aarav Sharma",
    family_id: "F01",
    age: 10,
    is_elder: false,
    wheelchair: false,
    is_minor: true,
    can_be_guardian: false,
    side: "bride",
    diet: "veg",
  },
];

const SAMPLE_GRID: WarmthGrid = {
  x_coords: [6, 18],
  y_coords: [4, 14],
  values: [
    [0.8, -0.4],
    [0.1, -0.6],
  ],
  min_val: -0.6,
  max_val: 0.8,
};

const SAMPLE_LATE_DEMO: Guest[] = [
  {
    id: "G_LATE_01",
    name: "Rajesh Kulkarni",
    family_id: "F_LATE_DEMO",
    age: 42,
    is_elder: false,
    wheelchair: false,
    is_minor: false,
    can_be_guardian: true,
    side: "bride",
    diet: "veg",
    is_late_rsvp: true,
  },
  {
    id: "G_LATE_02",
    name: "Sunita Kulkarni",
    family_id: "F_LATE_DEMO",
    age: 39,
    is_elder: false,
    wheelchair: false,
    is_minor: false,
    can_be_guardian: true,
    side: "bride",
    diet: "veg",
    is_late_rsvp: true,
  },
  {
    id: "G_LATE_03",
    name: "Pooja Kulkarni",
    family_id: "F_LATE_DEMO",
    age: 74,
    is_elder: true,
    wheelchair: false,
    is_minor: false,
    can_be_guardian: true,
    side: "bride",
    diet: "veg",
    is_late_rsvp: true,
  },
  {
    id: "G_LATE_04",
    name: "Anaya Kulkarni",
    family_id: "F_LATE_DEMO",
    age: 11,
    is_elder: false,
    wheelchair: false,
    is_minor: true,
    can_be_guardian: false,
    side: "bride",
    diet: "veg",
    is_late_rsvp: true,
  },
  {
    id: "G_LATE_05",
    name: "Vihaan Kulkarni",
    family_id: "F_LATE_DEMO",
    age: 8,
    is_elder: false,
    wheelchair: false,
    is_minor: true,
    can_be_guardian: false,
    side: "bride",
    diet: "veg",
    is_late_rsvp: true,
  },
];

function guestMap(list: Guest[]): Record<string, Guest> {
  return Object.fromEntries(list.map((g) => [g.id, g]));
}

describe("FloorPlan", () => {
  const baseAssignment = {
    G001: "T01",
    G002: "T01",
    G003: "T02",
    G004: "T03",
  };

  it("renders SVG role/aria summary, tables, non-color zone glyphs/patterns, and guest shapes", () => {
    const { container } = render(
      <FloorPlan
        venue={SAMPLE_VENUE}
        tables={SAMPLE_TABLES}
        guests={SAMPLE_GUESTS}
        warmthGrid={SAMPLE_GRID}
        assignment={baseAssignment}
        selectedGuestId={null}
        frozenIds={new Set(["G001"])}
        movedGuestIds={new Set(["G003"])}
        newGuestIds={new Set()}
        highlightTableId={null}
        onSelectGuest={vi.fn()}
        onSelectTable={vi.fn()}
      />,
    );

    const svg = screen.getByRole("group", { name: /seating floor plan/i });
    const svgLabel = svg.getAttribute("aria-label") ?? "";
    expect(svgLabel).toContain("Test Pavilion");
    expect(svgLabel).toContain("24 by 18 meters");
    expect(svgLabel).toContain("3 tables (1 warm, 1 neutral, 1 draughty)");
    expect(svgLabel).toContain("4 of 4 guests seated");
    expect(svgLabel).toContain("1 active heaters");

    // Non-color draught hatch pattern and reserve badge exist
    expect(container.querySelector("pattern#fp-draught-hatch")).not.toBeNull();
    expect(container.querySelector('circle[fill="url(#fp-draught-hatch)"]')).not.toBeNull();
    // Warm table dashed inner ring + flame path inside warm table group
    const warmTable = screen.getByRole("button", { name: /Table T01 3\/10 seats, warm zone/i });
    expect(warmTable.getAttribute("aria-label")).toContain("accessible aisle table");
    expect(warmTable.querySelector('circle[stroke="#D95D39"]')).not.toBeNull();
    expect(warmTable.querySelector('path[fill="#FFFDF5"]')).not.toBeNull();

    // Draughty reserve table shows R badge + snowflake lines
    const draughtTable = screen.getByRole("button", { name: /Table T03 1\/10 R seats, draughty zone/i });
    expect(draughtTable.getAttribute("aria-label")).toContain("reserve table");
    expect(within(draughtTable).getByText("R")).toBeInTheDocument();
    expect(draughtTable.querySelectorAll('line[stroke="#FFFFFF"]').length).toBeGreaterThanOrEqual(3);

    // Distinct guest shapes: Elder diamond polygon, Wheelchair rounded-square rect, Frozen padlock
    const elderChip = screen.getByRole("button", { name: /Dadi Sharma, table T01, elder, frozen/i });
    expect(elderChip.querySelector("polygon")).not.toBeNull();
    expect(elderChip.querySelector('rect[fill="#F5B841"]')).not.toBeNull();

    const wcChip = screen.getByRole("button", { name: /Ramesh Chacha, table T01, wheelchair/i });
    expect(wcChip.querySelector('rect[rx="3"]')).not.toBeNull();
    expect(wcChip.querySelectorAll('line[stroke="#FFFFFF"]').length).toBe(2);
  });

  it("dims non-matching chips/tables and highlights searchMatchIds", () => {
    render(
      <FloorPlan
        venue={SAMPLE_VENUE}
        tables={SAMPLE_TABLES}
        guests={SAMPLE_GUESTS}
        warmthGrid={SAMPLE_GRID}
        assignment={baseAssignment}
        selectedGuestId={null}
        frozenIds={new Set()}
        movedGuestIds={new Set()}
        newGuestIds={new Set()}
        highlightTableId={null}
        searchMatchIds={new Set(["G003"])}
        onSelectGuest={vi.fn()}
        onSelectTable={vi.fn()}
      />,
    );

    expect(screen.getByRole("group", { name: /seating floor plan/i }).getAttribute("aria-label")).toContain(
      "1 search matches highlighted",
    );

    const matchedChip = screen.getByRole("button", { name: /Suresh Mama.*search match/i });
    const dimmedChip = screen.getByRole("button", { name: /Dadi Sharma, table T01/i });
    expect(matchedChip.getAttribute("opacity")).toBe("1");
    expect(dimmedChip.getAttribute("opacity")).toBe("0.22");

    const matchedTable = screen.getByRole("button", { name: /Table T02 1\/10 seats, neutral zone/i });
    const dimmedTable = screen.getByRole("button", { name: /Table T01 3\/10 seats, warm zone/i });
    expect(matchedTable.getAttribute("opacity")).toBe("1");
    expect(dimmedTable.getAttribute("opacity")).toBe("0.72");
  });

  it("supports keyboard Enter and Space on tables and guest chips and toggles toolbar buttons", async () => {
    const user = userEvent.setup();
    const onSelectGuest = vi.fn();
    const onSelectTable = vi.fn();

    render(
      <FloorPlan
        venue={SAMPLE_VENUE}
        tables={SAMPLE_TABLES}
        guests={SAMPLE_GUESTS}
        warmthGrid={SAMPLE_GRID}
        assignment={baseAssignment}
        selectedGuestId={null}
        frozenIds={new Set()}
        movedGuestIds={new Set()}
        newGuestIds={new Set()}
        highlightTableId={null}
        onSelectGuest={onSelectGuest}
        onSelectTable={onSelectTable}
      />,
    );

    const t01 = screen.getByRole("button", { name: /Table T01 3\/10 seats, warm zone/i });
    fireEvent.keyDown(t01, { key: "Enter" });
    fireEvent.keyDown(t01, { key: " " });
    expect(onSelectTable).toHaveBeenNthCalledWith(1, "T01");
    expect(onSelectTable).toHaveBeenNthCalledWith(2, "T01");

    const g001 = screen.getByRole("button", { name: /Dadi Sharma, table T01/i });
    fireEvent.keyDown(g001, { key: "Enter" });
    fireEvent.keyDown(g001, { key: " " });
    expect(onSelectGuest).toHaveBeenNthCalledWith(1, "G001");
    expect(onSelectGuest).toHaveBeenNthCalledWith(2, "G001");
    expect(onSelectTable).toHaveBeenCalledTimes(2); // propagation stopped

    const heatmapBtn = screen.getByRole("button", { name: /Heatmap/i });
    expect(heatmapBtn).toHaveAttribute("aria-pressed", "true");
    await user.click(heatmapBtn);
    expect(heatmapBtn).toHaveAttribute("aria-pressed", "false");

    const feudsBtn = screen.getByRole("button", { name: /Feud Pairs \(1\)/i });
    expect(feudsBtn).toHaveAttribute("aria-pressed", "false");
    await user.click(feudsBtn);
    expect(feudsBtn).toHaveAttribute("aria-pressed", "true");
  });
});

describe("WhyHerePanel", () => {
  const byId = guestMap(SAMPLE_GUESTS);

  it("renders reasons, feud separation status, and toggles Freeze aria-pressed", async () => {
    const user = userEvent.setup();
    const onToggleFreeze = vi.fn();
    const onClose = vi.fn();

    const { rerender } = render(
      <WhyHerePanel
        guest={SAMPLE_GUESTS[1]}
        table={SAMPLE_TABLES[0]}
        reasons={["Wheelchair guest placed at accessible aisle table T01", "Kept apart from Suresh Mama"]}
        isFrozen={false}
        onToggleFreeze={onToggleFreeze}
        onClose={onClose}
        assignment={{ G002: "T01", G003: "T02" }}
        guestsById={byId}
      />,
    );

    expect(screen.getByText("Ramesh Chacha")).toBeInTheDocument();
    expect(screen.getByText("Wheelchair guest placed at accessible aisle table T01")).toBeInTheDocument();
    expect(screen.getByText("Kept apart from Suresh Mama")).toBeInTheDocument();
    expect(screen.getByText("Separated (T01 vs T02)")).toBeInTheDocument();
    expect(screen.getByText("Warm Zone")).toBeInTheDocument();
    expect(screen.getByText("Accessible")).toBeInTheDocument();

    const freezeBtn = screen.getByRole("button", { name: /Freeze \/ Printed Card/i });
    expect(freezeBtn).toHaveAttribute("aria-pressed", "false");
    await user.click(freezeBtn);
    expect(onToggleFreeze).toHaveBeenCalledWith("G002");

    rerender(
      <WhyHerePanel
        guest={SAMPLE_GUESTS[1]}
        table={SAMPLE_TABLES[0]}
        reasons={["Printed card frozen at T01"]}
        isFrozen={true}
        onToggleFreeze={onToggleFreeze}
        onClose={onClose}
        assignment={{ G002: "T01", G003: "T01" }}
        guestsById={byId}
      />,
    );

    expect(screen.getByText("Frozen Card")).toBeInTheDocument();
    expect(screen.getByText("Same table (T01)")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Printed Card Frozen — Unlock Seat/i })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    await user.click(screen.getByRole("button", { name: /Close guest inspector/i }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});

describe("LateRsvpModal", () => {
  it("renders nothing when closed and associates htmlFor/id labels when open", () => {
    const { rerender } = render(
      <LateRsvpModal
        open={false}
        onClose={vi.fn()}
        onSubmit={vi.fn()}
        lateDemoGuests={SAMPLE_LATE_DEMO}
        frozenCount={3}
        loading={false}
      />,
    );
    expect(screen.queryByRole("dialog")).toBeNull();

    rerender(
      <LateRsvpModal
        open={true}
        onClose={vi.fn()}
        onSubmit={vi.fn()}
        lateDemoGuests={SAMPLE_LATE_DEMO}
        frozenCount={3}
        loading={false}
      />,
    );

    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(screen.getByLabelText(/Family Name/i)).toBeRequired();
    expect(screen.getByLabelText(/Family Size/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Wedding Side/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Diet Preference/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Minors \(under 18\)/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Includes elder/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Wheelchair user/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Freeze current elders/i)).toBeChecked();
  });

  it("loads Demo Family of 5, updates guardian hint on size change, submits payload, and handles Escape", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const onClose = vi.fn();

    render(
      <LateRsvpModal
        open={true}
        onClose={onClose}
        onSubmit={onSubmit}
        lateDemoGuests={SAMPLE_LATE_DEMO}
        frozenCount={4}
        loading={false}
      />,
    );

    // Click Demo Family loader
    await user.click(screen.getByRole("button", { name: /Use Demo Family of 5/i }));
    expect(screen.getByRole("button", { name: /Loaded: Demo Family/i })).toBeInTheDocument();
    expect(screen.getByText("Guests to Add (5)")).toBeInTheDocument();
    expect(screen.getByText(/3 adult guardians included for 2 minors/i)).toBeInTheDocument();

    // Submit demo family
    await user.click(screen.getByRole("button", { name: /Seat 5 Guests & Repair/i }));
    expect(onSubmit).toHaveBeenCalledTimes(1);
    expect(onSubmit.mock.calls[0][0].newGuests).toHaveLength(5);
    expect(onSubmit.mock.calls[0][0].autoFreezeElders).toBe(true);

    // Guardian hint adapts & disables minors when size drops to 1
    await user.selectOptions(screen.getByLabelText(/Family Size/i), "1");
    expect(screen.getByLabelText(/Minors \(under 18\)/i)).toBeDisabled();
    expect(screen.getByText(/1 adult · no guardian constraint needed/i)).toBeInTheDocument();

    // Escape closes dialog
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("blocks Escape close while loading and displays repairing label", () => {
    const onClose = vi.fn();
    render(
      <LateRsvpModal
        open={true}
        onClose={onClose}
        onSubmit={vi.fn()}
        lateDemoGuests={SAMPLE_LATE_DEMO}
        frozenCount={0}
        loading={true}
      />,
    );

    expect(screen.getByRole("button", { name: /Repairing Seating/i })).toBeDisabled();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).not.toHaveBeenCalled();
  });
});

describe("ConflictPanel", () => {
  const infeasibleReport: ConflictReport = {
    feasible: false,
    hard_violations: 14,
    summary: "14 elders need non-draughty seats but only 0 seats are available (deficit 14).",
    conflicts: [
      {
        kind: "elder_draughty",
        message: "Both heaters are disabled, exposing elders to window draughts.",
        required: 14,
        available: 0,
        deficit: 14,
      },
      {
        kind: "wheelchair_slots",
        message: "Accessible slots are adequate.",
        required: 6,
        available: 12,
        deficit: 0,
      },
    ],
    fixes: [
      {
        id: "fix-enable-heaters",
        title: "Turn on existing heaters (H1, H2)",
        description: "Restores warm zone around central tables immediately.",
        impact: "Resolves all 14 deficits",
        action_type: "add_heater",
        params: { enable_heater_ids: ["H1", "H2"] },
      },
      {
        id: "fix-relax-draught",
        title: "Add 2 portable heaters near perimeter",
        description: "Provides extra thermal buffer along side walls.",
        impact: "+20 non-draughty seats",
        action_type: "add_table",
        params: { count: 2 },
      },
    ],
  };

  it("renders progressbar shortage bars, >= 2 fixes, and Apply Fix: Turn Heaters On button", async () => {
    const user = userEvent.setup();
    const onApplyBaseline = vi.fn();

    render(
      <ConflictPanel
        conflict={infeasibleReport}
        onApplyBaseline={onApplyBaseline}
        scenario="heater_off"
      />,
    );

    expect(screen.getByText("Infeasible Seating Plan")).toBeInTheDocument();
    expect(screen.getByText("14 hard violations")).toBeInTheDocument();

    const bars = screen.getAllByRole("progressbar");
    expect(bars).toHaveLength(2);
    expect(bars[0]).toHaveAttribute("aria-valuenow", "0");
    expect(bars[0]).toHaveAttribute("aria-valuemin", "0");
    expect(bars[0]).toHaveAttribute("aria-valuemax", "14");
    expect(bars[0].getAttribute("aria-label")).toContain("0 available out of 14 required");

    expect(bars[1]).toHaveAttribute("aria-valuenow", "12");
    expect(bars[1]).toHaveAttribute("aria-valuemax", "12");
    expect(screen.getByText("Advisory")).toBeInTheDocument();

    expect(screen.getByText("Ranked Deterministic Fixes (2)")).toBeInTheDocument();
    expect(screen.getByText("Turn on existing heaters (H1, H2)")).toBeInTheDocument();
    expect(screen.getByText("Add 2 portable heaters near perimeter")).toBeInTheDocument();

    const applyBtn = screen.getByRole("button", { name: /Apply Fix: Turn Heaters On/i });
    await user.click(applyBtn);
    expect(onApplyBaseline).toHaveBeenCalledTimes(1);
  });

  it("hides Turn Heaters On CTA on baseline scenario and renders feasible state", () => {
    const { rerender } = render(
      <ConflictPanel conflict={infeasibleReport} onApplyBaseline={vi.fn()} scenario="baseline" />,
    );
    expect(screen.queryByRole("button", { name: /Apply Fix: Turn Heaters On/i })).toBeNull();

    rerender(
      <ConflictPanel
        conflict={{
          feasible: true,
          hard_violations: 0,
          summary: "All hard constraints are satisfied.",
          conflicts: [],
          fixes: [],
        }}
        onApplyBaseline={vi.fn()}
        scenario="baseline"
      />,
    );
    expect(screen.getByText("All Hard Constraints Satisfied")).toBeInTheDocument();
  });
});

describe("RippleDiffPanel", () => {
  const byId = guestMap([...SAMPLE_GUESTS, ...SAMPLE_LATE_DEMO]);

  it("renders added/moved/frozen_moved counts and handles clicking new and moved guest rows", async () => {
    const user = userEvent.setup();
    const onSelectGuest = vi.fn();
    const diff: RippleDiff = {
      added_guests: ["G_LATE_01", "G_LATE_03"],
      moved_guests: [
        {
          guest_id: "G003",
          name: "Suresh Mama",
          from_table: "T02",
          to_table: "T03",
          is_new: false,
          reason: "Moved from T02 to T03 to make room for Kulkarni family",
        },
      ],
      moved_count: 1,
      frozen_moved_count: 0,
      frozen_count: 14,
    };

    render(<RippleDiffPanel diff={diff} guestsById={byId} onSelectGuest={onSelectGuest} />);

    expect(screen.getByText("+2")).toBeInTheDocument();
    expect(screen.getByText("14")).toBeInTheDocument();
    expect(screen.getByText("Existing Guests Moved (1)")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Pooja Kulkarni/i }));
    expect(onSelectGuest).toHaveBeenCalledWith("G_LATE_03");

    await user.click(screen.getByRole("button", { name: /Suresh Mama/i }));
    expect(onSelectGuest).toHaveBeenCalledWith("G003");
  });

  it("renders zero-move state cleanly and shows non-zero frozen_moved count", () => {
    const { rerender } = render(
      <RippleDiffPanel
        diff={{
          added_guests: ["G_LATE_01"],
          moved_guests: [],
          moved_count: 0,
          frozen_moved_count: 0,
          frozen_count: 14,
        }}
        guestsById={byId}
        onSelectGuest={vi.fn()}
      />,
    );

    expect(
      screen.getByText(/Zero existing guests moved! New family fit cleanly into open seats/i),
    ).toBeInTheDocument();

    rerender(
      <RippleDiffPanel
        diff={{
          added_guests: ["G_LATE_01"],
          moved_guests: [],
          moved_count: 0,
          frozen_moved_count: 2,
          frozen_count: 14,
        }}
        guestsById={byId}
        onSelectGuest={vi.fn()}
      />,
    );
    expect(screen.getByText("2")).toBeInTheDocument();
  });
});
