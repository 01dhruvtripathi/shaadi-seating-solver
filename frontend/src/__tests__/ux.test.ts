import "./setup";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DICTS, LANG_STORAGE_KEY, loadSavedLang, saveLang, t } from "../i18n";
import {
  CSV_TEMPLATE,
  SAMPLE_BAD_CSV,
  autoDetectColumns,
  parseCsvRows,
  parseGuestsCsv,
} from "../utils/csvImport";
import { DEMO_STORY_STEPS, DEMO_STORY_TOTAL_MS, getDemoStoryStep } from "../utils/demoStory";
import { HistoryStack, previewRepairHint } from "../utils/ruleCheck";
import {
  buildShareUrl,
  copyTextToClipboard,
  formatWhatsAppSummary,
  getEventIdFromUrl,
  setEventIdInUrl,
} from "../utils/share";
import type { Guest, Table } from "../types";

function placeholders(str: string): string[] {
  return [...str.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
}

afterEach(() => {
  localStorage.clear();
  window.history.replaceState(null, "", "/");
  vi.restoreAllMocks();
});

describe("i18n key parity and helpers", () => {
  it("has 100% key parity, non-empty strings, and matching {placeholders} between en and hi", () => {
    const enKeys = Object.keys(DICTS.en).sort();
    const hiKeys = Object.keys(DICTS.hi).sort();
    expect(enKeys.length).toBeGreaterThan(100);
    expect(hiKeys).toEqual(enKeys);

    for (const key of enKeys) {
      const enVal = DICTS.en[key as keyof typeof DICTS.en];
      const hiVal = DICTS.hi[key as keyof typeof DICTS.hi];
      expect(enVal.trim().length, `empty en key: ${key}`).toBeGreaterThan(0);
      expect(hiVal.trim().length, `empty hi key: ${key}`).toBeGreaterThan(0);
      expect(placeholders(hiVal), `placeholder mismatch on ${key}`).toEqual(placeholders(enVal));
    }
  });

  it("interpolates variables and persists language selection in localStorage", () => {
    expect(loadSavedLang()).toBe("en");
    saveLang("hi");
    expect(localStorage.getItem(LANG_STORAGE_KEY)).toBe("hi");
    expect(loadSavedLang()).toBe("hi");

    const enLine = t("en", "summary.line", { total: 400, broken: 0, warmElders: 14, wcOk: 6 });
    expect(enLine).toContain("400");
    expect(enLine).toContain("14");
    expect(enLine).toContain("6");

    const hiLine = t("hi", "summary.line", { total: 400, broken: 0, warmElders: 14, wcOk: 6 });
    expect(hiLine).toContain("400");
    expect(hiLine).not.toBe(enLine);
  });
});

describe("csvImport", () => {
  it("parses RFC-4180 quotes, BOM, CRLF, and blank lines", () => {
    const raw = '\uFEFFname,age,family\r\n"Sharma, ""Dadi"" Ji",74,F01\r\n\r\nRohan Verma,32,F01\r\n';
    const rows = parseCsvRows(raw);
    expect(rows).toHaveLength(3);
    expect(rows[1]).toEqual(['Sharma, "Dadi" Ji', "74", "F01"]);
    expect(rows[2]).toEqual(["Rohan Verma", "32", "F01"]);
  });

  it("auto-detects header aliases case-insensitively", () => {
    const res = autoDetectColumns([
      "Full Name",
      "Years",
      "Household",
      "Meal",
      "WC",
      "Keep Apart From",
    ]);
    expect(res.columns.map((d) => d.field)).toEqual([
      "name",
      "age",
      "family",
      "diet",
      "wheelchair",
      "keep_apart",
    ]);
  });

  it("imports CSV_TEMPLATE cleanly with 0 errors", () => {
    const res = parseGuestsCsv(CSV_TEMPLATE);
    expect(res.errors).toHaveLength(0);
    expect(res.skippedRows).toBe(0);
    expect(res.guests.length).toBeGreaterThanOrEqual(3);
  });

  it("parses SAMPLE_BAD_CSV returning 5 valid rows and 3 skipped bad rows with fix hints", () => {
    const res = parseGuestsCsv(SAMPLE_BAD_CSV);
    expect(res.guests).toHaveLength(5);
    expect(res.skippedRows).toBe(3);
    expect(res.errors.length).toBeGreaterThanOrEqual(3);
    for (const err of res.errors) {
      expect(err.row).toBeGreaterThan(1);
      expect(err.message.length).toBeGreaterThan(5);
      expect(err.fixHint.length).toBeGreaterThan(5);
    }
  });
});

describe("share, demoStory, HistoryStack, and previewRepairHint", () => {
  it("reads/updates ?event= URL, builds share URL, formats WhatsApp summary, and copies text", async () => {
    expect(getEventIdFromUrl()).toBeNull();
    setEventIdInUrl("shaadi-abc12345");
    expect(getEventIdFromUrl()).toBe("shaadi-abc12345");
    expect(buildShareUrl("shaadi-abc12345")).toContain("event=shaadi-abc12345");

    const summary = formatWhatsAppSummary({
      eventName: "Verma Wedding",
      totalGuests: 400,
      rulesBroken: 0,
      warmElders: 14,
      totalElders: 14,
      wcOk: 6,
      totalWc: 6,
      tablesUsed: 41,
      shareUrl: "https://example.com/?event=shaadi-abc12345",
      lang: "en",
    });
    expect(summary).toContain("Verma Wedding");
    expect(summary).toContain("400");
    expect(summary).toContain("shaadi-abc12345");

    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });
    expect(await copyTextToClipboard("hello")).toBe(true);
    expect(writeText).toHaveBeenCalledWith("hello");
  });

  it("defines 5 demo story steps referencing valid i18n keys", () => {
    expect(DEMO_STORY_STEPS).toHaveLength(5);
    expect(DEMO_STORY_TOTAL_MS).toBeGreaterThan(0);
    for (const step of DEMO_STORY_STEPS) {
      expect(DICTS.en[step.captionKey]).toBeTruthy();
      expect(DICTS.hi[step.captionKey]).toBeTruthy();
    }
    expect(getDemoStoryStep(99).id).toBe(DEMO_STORY_STEPS[4].id);
    expect(getDemoStoryStep(-5).id).toBe(DEMO_STORY_STEPS[0].id);
  });

  it("enforces 20-step immutable HistoryStack undo/redo and generates repair shift preview", () => {
    let stack = new HistoryStack<number>(0);
    for (let i = 1; i <= 25; i++) {
      stack = stack.push(i);
    }
    expect(stack.present).toBe(25);
    expect(stack.past.length).toBeLessThanOrEqual(20);
    expect(stack.canUndo).toBe(true);
    expect(stack.canRedo).toBe(false);

    const undone = stack.undo();
    expect(undone.present).toBe(24);
    expect(undone.canRedo).toBe(true);
    expect(undone.redo().present).toBe(25);
    expect(stack.clear(0).canUndo).toBe(false);

    const tables: Table[] = [
      { id: "T1", x: 5, y: 5, capacity: 2, accessible: true, near_aisle: true, warmth: 1, zone: "warm", label: "T1" },
      { id: "T2", x: 15, y: 5, capacity: 4, accessible: false, near_aisle: false, warmth: 0, zone: "neutral", label: "T2" },
    ];
    const existing: Guest[] = [
      { id: "G1", name: "Asha", family_id: "F1", age: 35 },
      { id: "G2", name: "Rohan", family_id: "F1", age: 37 },
    ];
    const incoming: Guest[] = [
      { id: "GN1", name: "Dadi Late", family_id: "F_LATE", age: 76, is_elder: true },
    ];
    const hint = previewRepairHint(existing, tables, { G1: "T1", G2: "T1" }, incoming, new Set());
    expect(hint.suggestedTables.length).toBeGreaterThan(0);
    expect(hint.estimatedMoves).toBeGreaterThanOrEqual(0);
  });
});
