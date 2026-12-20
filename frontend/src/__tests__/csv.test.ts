import { describe, expect, it, vi } from "vitest";
import { buildSeatingCsv, downloadSeatingCsv } from "../utils/csv";
import type { Guest, PlanResult, Table } from "../types";

function makeTable(overrides: Partial<Table> = {}): Table {
  return {
    id: "T01",
    x: 10,
    y: 8,
    capacity: 10,
    accessible: true,
    near_aisle: true,
    warmth: 0.9,
    zone: "warm",
    label: "Table 1",
    ...overrides,
  };
}

function makeGuest(overrides: Partial<Guest> = {}): Guest {
  return {
    id: "G001",
    name: "Asha Sharma",
    family_id: "F01",
    age: 74,
    is_elder: true,
    wheelchair: false,
    side: "bride",
    diet: "veg",
    frozen: false,
    ...overrides,
  };
}

function makePlan(
  assignment: Record<string, string>,
  reasons: Record<string, string[]> = {},
): PlanResult {
  return {
    flavor: "comfort",
    flavor_label: "Comfort-first",
    seed: 1,
    assignment,
    reasons,
    violations: [],
    hard_violations: 0,
    cost: {
      hard_cost: 0,
      soft_cost: 12,
      total_cost: 12,
      family_split: 0,
      elder_warmth: 0,
      side_imbalance: 0,
      diet_split: 0,
      friend_split: 0,
      move_penalty: 0,
    },
    elapsed_sec: 0.4,
    iterations: 1000,
  };
}

describe("buildSeatingCsv", () => {
  it("writes expected header and sorts rows by table_id then guest_id", () => {
    const tables = [
      makeTable({ id: "T01", zone: "warm" }),
      makeTable({ id: "T02", zone: "draughty" }),
    ];
    const guests = [
      makeGuest({ id: "G003", name: "Unseated Guest" }),
      makeGuest({ id: "G002", name: "Rohan Verma", age: 35, is_elder: false }),
      makeGuest({ id: "G001", name: "Meera Verma", age: 72, is_elder: true }),
    ];
    const plan = makePlan(
      { G001: "T02", G002: "T01" },
      { G002: ["Near family", "Warm zone"] },
    );

    const csv = buildSeatingCsv(guests, tables, plan, new Set(["G002"]));
    const lines = csv.split("\r\n");

    expect(lines).toHaveLength(4);
    expect(lines[0]).toBe(
      "guest_id,name,family_id,table_id,table_zone,age,is_elder,wheelchair,side,diet,frozen,reasons",
    );
    expect(lines[1]).toBe(
      "G002,Rohan Verma,F01,T01,warm,35,false,false,bride,veg,true,Near family | Warm zone",
    );
    expect(lines[2]).toBe(
      "G001,Meera Verma,F01,T02,draughty,72,true,false,bride,veg,false,",
    );
    expect(lines[3]).toBe(
      "G003,Unseated Guest,F01,,,74,true,false,bride,veg,false,",
    );
  });

  it("applies RFC-4180 quoting for commas, double quotes, and newlines", () => {
    const tables = [makeTable({ id: "T01" })];
    const guests = [
      makeGuest({
        id: "G010",
        name: 'Sharma, "Dadi" Ji',
        family_id: "F_QUOTE,1",
      }),
    ];
    const plan = makePlan(
      { G010: "T01" },
      { G010: ['Line 1\nLine 2', 'Kept away from "Chacha", T09'] },
    );

    const csv = buildSeatingCsv(guests, tables, plan, new Set());
    // Split only first line break (header uses \r\n; cell newline is bare \n inside quotes)
    const body = csv.slice(csv.indexOf("\r\n") + 2);
    expect(body).toContain('"Sharma, ""Dadi"" Ji"');
    expect(body).toContain('"F_QUOTE,1"');
    expect(body).toContain('"Line 1\nLine 2 | Kept away from ""Chacha"", T09"');
  });

  it("neutralizes spreadsheet formula injection prefixes (=, +, -, @, tab, CR)", () => {
    const tables = [makeTable({ id: "T01" })];
    const cases: Array<{ id: string; name: string; expectedCell: string }> = [
      { id: "G1", name: "=SUM(A1:A2)", expectedCell: "'=SUM(A1:A2)" },
      { id: "G2", name: "+1+1", expectedCell: "'+1+1" },
      { id: "G3", name: "-2*3", expectedCell: "'-2*3" },
      { id: "G4", name: "@cmd|' /C calc'!A0", expectedCell: "'@cmd|' /C calc'!A0" },
      { id: "G5", name: "\tTAB", expectedCell: "'\tTAB" },
      { id: "G6", name: "\rCR", expectedCell: "\"'\rCR\"" },
      { id: "G7", name: " =cmd|'/C calc'!A0", expectedCell: "' =cmd|'/C calc'!A0" },
      { id: "G8", name: "  +1+1", expectedCell: "'  +1+1" },
      { id: "G9", name: "\n=SUM(1,1)", expectedCell: "\"'\n=SUM(1,1)\"" },
      { id: "G10", name: "  10", expectedCell: "  10" },
    ];

    for (const c of cases) {
      const csv = buildSeatingCsv(
        [makeGuest({ id: c.id, name: c.name })],
        tables,
        makePlan({ [c.id]: "T01" }),
        new Set(),
      );
      const dataRow = csv.slice(csv.indexOf("\r\n") + 2);
      expect(dataRow.startsWith(`${c.id},${c.expectedCell},`)).toBe(true);
    }

    // Also neutralize formula prefix inside reasons and quote when needed
    const formulaReason = buildSeatingCsv(
      [makeGuest({ id: "G7", name: "Safe" })],
      tables,
      makePlan({ G7: "T01" }, { G7: ['=HYPERLINK("http://evil")'] }),
      new Set(),
    );
    const dataRow = formulaReason.slice(formulaReason.indexOf("\r\n") + 2);
    expect(dataRow).toContain('"\'=HYPERLINK(""http://evil"")"');
  });

  it("handles null plan and triggers browser download cleanly", () => {
    const guests = [makeGuest({ id: "G1", frozen: true })];
    const tables = [makeTable()];
    const csv = buildSeatingCsv(guests, tables, null, new Set());
    expect(csv).toContain("G1,Asha Sharma,F01,,,74,true,false,bride,veg,true,");

    vi.useFakeTimers();
    const createObjectURL = vi.fn(() => "blob:mock-url");
    const revokeObjectURL = vi.fn();
    const origCreate = URL.createObjectURL;
    const origRevoke = URL.revokeObjectURL;
    URL.createObjectURL = createObjectURL;
    URL.revokeObjectURL = revokeObjectURL;

    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    try {
      downloadSeatingCsv(guests, tables, null, new Set(), "test-plan.csv");
      expect(createObjectURL).toHaveBeenCalledTimes(1);
      expect(clickSpy).toHaveBeenCalledTimes(1);
      vi.advanceTimersByTime(1000);
      expect(revokeObjectURL).toHaveBeenCalledWith("blob:mock-url");
    } finally {
      clickSpy.mockRestore();
      URL.createObjectURL = origCreate;
      URL.revokeObjectURL = origRevoke;
      vi.useRealTimers();
    }
  });
});
