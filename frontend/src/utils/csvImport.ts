import { t, type Lang } from "../i18n";
import type { Diet, Guest, Side } from "../types";

export type CsvField =
  | "id"
  | "name"
  | "age"
  | "family"
  | "side"
  | "diet"
  | "wheelchair"
  | "needs"
  | "keep_apart";

export interface CsvRowError {
  row: number;
  field: CsvField | "file";
  message: string;
  fixHint: string;
  raw?: string;
}

export interface DetectedColumn {
  field: CsvField;
  header: string;
  index: number;
}

export interface CsvImportResult {
  guests: Guest[];
  errors: CsvRowError[];
  warnings: CsvRowError[];
  detectedColumns: DetectedColumn[];
  missingHeaders: CsvField[];
  totalRows: number;
  skippedRows: number;
}

interface ParsedCsvRow {
  rowNumber: number;
  cells: string[];
}

const HEADER_ALIASES: Record<CsvField, readonly string[]> = {
  id: ["id", "guest_id", "guestid"],
  name: ["name", "guest", "guest_name", "full_name", "fullname"],
  age: ["age", "years"],
  family: ["family", "family_id", "family_name", "group", "household"],
  side: ["side", "bride_groom", "bride_or_groom", "party"],
  diet: ["diet", "food", "meal", "dietary", "food_pref", "meal_pref"],
  wheelchair: [
    "wheelchair",
    "wc",
    "accessible",
    "mobility",
    "accessibility",
    "needs_wheelchair",
  ],
  needs: [
    "needs",
    "elder",
    "senior",
    "notes",
    "relation",
    "relation_note",
    "special_needs",
  ],
  keep_apart: [
    "keep_apart",
    "keep_apart_from",
    "feud",
    "feud_ids",
    "separate_from",
    "avoid",
    "do_not_seat_with",
  ],
};

function normalizeHeader(h: string): string {
  return h
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}

/**
 * RFC-4180 CSV parser handling quoted fields, escaped `""`, CRLF/LF/CR, BOM,
 * and skipping blank rows while keeping original 1-based line/row numbers.
 */
function parseCsvWithRowNumbers(input: string): ParsedCsvRow[] {
  const text = input.charCodeAt(0) === 0xfeff ? input.slice(1) : input;
  const rows: ParsedCsvRow[] = [];
  let row: string[] = [];
  let field = "";
  let inQuotes = false;
  let logicalRow = 1;
  let rowStart = 1;

  const flushRow = () => {
    row.push(field);
    field = "";
    const hasContent = row.some((c) => c.trim().length > 0);
    if (hasContent) {
      rows.push({ rowNumber: rowStart, cells: row });
    }
    row = [];
  };

  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"') {
        if (text[i + 1] === '"') {
          field += '"';
          i += 1;
        } else {
          inQuotes = false;
        }
      } else {
        if (ch === "\n") logicalRow += 1;
        field += ch;
      }
      continue;
    }

    if (ch === '"' && field.length === 0) {
      inQuotes = true;
    } else if (ch === ",") {
      row.push(field);
      field = "";
    } else if (ch === "\r") {
      if (text[i + 1] === "\n") i += 1;
      flushRow();
      logicalRow += 1;
      rowStart = logicalRow;
    } else if (ch === "\n") {
      flushRow();
      logicalRow += 1;
      rowStart = logicalRow;
    } else {
      field += ch;
    }
  }

  if (field.length > 0 || row.length > 0) {
    flushRow();
  }
  return rows;
}

/** Public pure RFC-4180 CSV parser returning non-empty rows as string arrays. */
export function parseCsvRows(input: string): string[][] {
  return parseCsvWithRowNumbers(input).map((r) => r.cells);
}

export function autoDetectColumns(headers: string[]): {
  columns: DetectedColumn[];
  indexByField: Partial<Record<CsvField, number>>;
} {
  const columns: DetectedColumn[] = [];
  const indexByField: Partial<Record<CsvField, number>> = {};

  for (let i = 0; i < headers.length; i++) {
    const raw = headers[i].trim();
    const norm = normalizeHeader(raw);
    if (!norm) continue;
    for (const [field, aliases] of Object.entries(HEADER_ALIASES) as Array<
      [CsvField, readonly string[]]
    >) {
      if (indexByField[field] !== undefined) continue;
      if (aliases.includes(norm)) {
        indexByField[field] = i;
        columns.push({ field, header: raw, index: i });
        break;
      }
    }
  }
  return { columns, indexByField };
}

function parseSide(raw: string): Side | null {
  const v = normalizeHeader(raw);
  if (!v) return "both";
  if (v === "bride" || v === "b" || v === "bride_side") return "bride";
  if (v === "groom" || v === "g" || v === "groom_side") return "groom";
  if (v === "both" || v === "mutual" || v === "common") return "both";
  return null;
}

function parseDiet(raw: string): Diet | null {
  const v = normalizeHeader(raw);
  if (!v) return "veg";
  if (v === "veg" || v === "vegetarian" || v === "v") return "veg";
  if (v === "jain" || v === "j") return "jain";
  if (
    v === "non_veg" ||
    v === "nonveg" ||
    v === "nv" ||
    v === "non_vegetarian"
  ) {
    return "non_veg";
  }
  return null;
}

function parseBool(raw: string): boolean | null {
  const v = normalizeHeader(raw);
  if (!v || v === "no" || v === "n" || v === "false" || v === "0") return false;
  if (
    v === "yes" ||
    v === "y" ||
    v === "true" ||
    v === "1" ||
    v === "wc" ||
    v === "wheelchair" ||
    v === "accessible"
  ) {
    return true;
  }
  return null;
}

function slugify(val: string): string {
  const s = val
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
  return s || "guest";
}

function splitKeepApart(raw: string): string[] {
  return raw
    .split(/[;|,]+/)
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

/**
 * Parse and validate guest CSV text, keeping valid rows and listing every
 * bad row with a plain-language fix hint (never fails silently).
 */
export function parseGuestsCsv(
  csvText: string,
  existingGuests: Guest[] = [],
  lang: Lang = "en",
): CsvImportResult {
  const parsed = parseCsvWithRowNumbers(csvText);
  if (parsed.length === 0) {
    return {
      guests: [],
      errors: [
        {
          row: 1,
          field: "file",
          message: t(lang, "errors.emptyCsv"),
          fixHint: t(lang, "import.fixMissingName"),
        },
      ],
      warnings: [],
      detectedColumns: [],
      missingHeaders: ["name", "age"],
      totalRows: 0,
      skippedRows: 0,
    };
  }

  const headerRow = parsed[0].cells;
  const { columns, indexByField } = autoDetectColumns(headerRow);
  const missingHeaders: CsvField[] = [];
  if (indexByField.name === undefined) missingHeaders.push("name");
  if (indexByField.age === undefined) missingHeaders.push("age");

  const dataRows = parsed.slice(1);
  const usedIds = new Set<string>(existingGuests.map((g) => g.id));
  const errors: CsvRowError[] = [];
  const warnings: CsvRowError[] = [];
  const guests: Guest[] = [];
  const pendingFeuds: Array<{ row: number; guest: Guest; refs: string[] }> = [];

  const getCell = (cells: string[], field: CsvField): string => {
    const idx = indexByField[field];
    return idx !== undefined ? (cells[idx] ?? "").trim() : "";
  };

  for (let i = 0; i < dataRows.length; i++) {
    const { rowNumber, cells } = dataRows[i];
    const rowErrors: CsvRowError[] = [];

    const name = getCell(cells, "name");
    if (!name) {
      rowErrors.push({
        row: rowNumber,
        field: "name",
        message: `${t(lang, "import.rowPrefix", { row: rowNumber })} ${t(lang, "import.errMissingName")}`,
        fixHint: t(lang, "import.fixMissingName"),
        raw: cells.join(","),
      });
    }

    const rawAge = getCell(cells, "age");
    let age = 0;
    if (!rawAge) {
      rowErrors.push({
        row: rowNumber,
        field: "age",
        message: `${t(lang, "import.rowPrefix", { row: rowNumber })} ${t(lang, "import.errAgeMissing")}`,
        fixHint: t(lang, "import.fixAgeMissing"),
        raw: rawAge,
      });
    } else if (!/^\d+$/.test(rawAge)) {
      rowErrors.push({
        row: rowNumber,
        field: "age",
        message: `${t(lang, "import.rowPrefix", { row: rowNumber })} ${t(lang, "import.errAgeInvalid", { val: rawAge })}`,
        fixHint: t(lang, "import.fixAgeInvalid"),
        raw: rawAge,
      });
    } else {
      age = Number.parseInt(rawAge, 10);
      if (!Number.isInteger(age) || age < 0 || age > 120) {
        rowErrors.push({
          row: rowNumber,
          field: "age",
          message: `${t(lang, "import.rowPrefix", { row: rowNumber })} ${t(lang, "import.errAgeInvalid", { val: rawAge })}`,
          fixHint: t(lang, "import.fixAgeInvalid"),
          raw: rawAge,
        });
      }
    }

    const rawSide = getCell(cells, "side");
    const side = parseSide(rawSide);
    if (side === null) {
      rowErrors.push({
        row: rowNumber,
        field: "side",
        message: `${t(lang, "import.rowPrefix", { row: rowNumber })} ${t(lang, "import.errSideInvalid", { val: rawSide })}`,
        fixHint: t(lang, "import.fixSideInvalid"),
        raw: rawSide,
      });
    }

    const rawDiet = getCell(cells, "diet");
    const diet = parseDiet(rawDiet);
    if (diet === null) {
      rowErrors.push({
        row: rowNumber,
        field: "diet",
        message: `${t(lang, "import.rowPrefix", { row: rowNumber })} ${t(lang, "import.errDietInvalid", { val: rawDiet })}`,
        fixHint: t(lang, "import.fixDietInvalid"),
        raw: rawDiet,
      });
    }

    const rawWc = getCell(cells, "wheelchair");
    const wc = parseBool(rawWc);
    if (wc === null) {
      rowErrors.push({
        row: rowNumber,
        field: "wheelchair",
        message: `${t(lang, "import.rowPrefix", { row: rowNumber })} ${t(lang, "import.errWheelchairInvalid", { val: rawWc })}`,
        fixHint: t(lang, "import.fixWheelchairInvalid"),
        raw: rawWc,
      });
    }

    const explicitId = getCell(cells, "id");
    if (explicitId && usedIds.has(explicitId)) {
      rowErrors.push({
        row: rowNumber,
        field: "id",
        message: `${t(lang, "import.rowPrefix", { row: rowNumber })} ${t(lang, "import.errDupId", { val: explicitId })}`,
        fixHint: t(lang, "import.fixDupId"),
        raw: explicitId,
      });
    }

    if (rowErrors.length > 0) {
      errors.push(...rowErrors);
      continue;
    }

    let id = explicitId;
    if (!id) {
      const base = `g_${slugify(name)}`;
      id = `${base}_${rowNumber}`;
      let suffix = 1;
      while (usedIds.has(id)) {
        id = `${base}_${rowNumber}_${suffix++}`;
      }
    }
    usedIds.add(id);

    const familyRaw = getCell(cells, "family");
    const familyId = familyRaw || `${slugify(name)}_family`;
    const needsRaw = getCell(cells, "needs");
    const needsLower = needsRaw.toLowerCase();
    const isMinor = age < 18;
    const isElder =
      age >= 70 ||
      /\b(elder|senior|nani|dadi|dada|nana|grandparent|warm)\b/.test(needsLower);
    const wheelchair =
      Boolean(wc) ||
      (!rawWc && /\b(wheelchair|wc|accessible)\b/.test(needsLower));

    const guest: Guest = {
      id,
      name,
      family_id: familyId,
      age,
      is_elder: isElder,
      elder_priority: isElder ? Math.max(1, age) + (wheelchair ? 15 : 0) : 0,
      wheelchair,
      is_minor: isMinor,
      can_be_guardian: !isMinor,
      side: side ?? "both",
      diet: diet ?? "veg",
      feud_ids: [],
      relation_note: needsRaw,
    };

    guests.push(guest);

    const keepApartRaw = getCell(cells, "keep_apart");
    if (keepApartRaw) {
      pendingFeuds.push({
        row: rowNumber,
        guest,
        refs: splitKeepApart(keepApartRaw),
      });
    }
  }

  // Resolve keep-apart references symmetrically across imported + existing guests
  const allGuests = [...existingGuests, ...guests];
  const byId = new Map(allGuests.map((g) => [g.id, g]));
  const byNameLower = new Map(allGuests.map((g) => [g.name.toLowerCase(), g]));
  const importedIds = new Set(guests.map((g) => g.id));

  for (const item of pendingFeuds) {
    for (const ref of item.refs) {
      const target = byId.get(ref) ?? byNameLower.get(ref.toLowerCase());
      if (!target) {
        warnings.push({
          row: item.row,
          field: "keep_apart",
          message: `${t(lang, "import.rowPrefix", { row: item.row })} ${t(lang, "import.warnUnknownKeepApart", { val: ref })}`,
          fixHint: t(lang, "import.fixUnknownKeepApart"),
          raw: ref,
        });
        continue;
      }
      if (target.id === item.guest.id) continue;
      if (!item.guest.feud_ids!.includes(target.id)) {
        item.guest.feud_ids!.push(target.id);
      }
      if (importedIds.has(target.id)) {
        target.feud_ids = target.feud_ids ?? [];
        if (!target.feud_ids.includes(item.guest.id)) {
          target.feud_ids.push(item.guest.id);
        }
      }
    }
  }

  // Check for minor-only families across imported + existing guests
  const famGroups = new Map<string, Guest[]>();
  for (const g of allGuests) {
    const list = famGroups.get(g.family_id) ?? [];
    list.push(g);
    famGroups.set(g.family_id, list);
  }
  const importedFamilies = new Set(guests.map((g) => g.family_id));
  for (const famId of importedFamilies) {
    const members = famGroups.get(famId) ?? [];
    const hasMinor = members.some((g) => g.is_minor || g.age < 18);
    const hasGuardian = members.some(
      (g) => !g.is_minor && g.age >= 18 && (g.can_be_guardian ?? true),
    );
    if (hasMinor && !hasGuardian) {
      warnings.push({
        row: 0,
        field: "family",
        message: t(lang, "import.warnMinorOnlyFamily", { family: famId }),
        fixHint: t(lang, "import.fixMinorOnlyFamily"),
      });
    }
  }

  const badRowNumbers = new Set(errors.map((e) => e.row));
  return {
    guests,
    errors,
    warnings,
    detectedColumns: columns,
    missingHeaders,
    totalRows: dataRows.length,
    skippedRows: badRowNumbers.size,
  };
}

export const CSV_TEMPLATE = [
  "name,age,family,side,diet,wheelchair,needs,keep_apart",
  "Nani Sharma,78,Sharma,bride,veg,no,elder warm seat,",
  "Asha Verma,42,Verma,bride,jain,yes,wheelchair aisle,",
  "Kabir Verma,10,Verma,bride,veg,no,child with parent,",
].join("\n");

/**
 * 8 data rows including 3 clearly invalid rows (rows 3, 5, 7) for quick testing/demo.
 */
export const SAMPLE_BAD_CSV = [
  "name,age,family,side,diet,wheelchair,needs,keep_apart",
  "Ramesh Chacha,56,Sharma,bride,veg,no,uncle,Suresh Mama",
  "Suresh Mama,58,Kapoor,groom,non_veg,no,uncle,Ramesh Chacha",
  "Bad Age Guest,abc,Sharma,bride,veg,no,sample bad age,",
  "Dadi ji,82,Verma,groom,jain,yes,elder warm seat,",
  ",34,Verma,bride,veg,no,missing name sample,",
  "Meera Patel,38,Patel,bride,veg,no,parent,",
  "Invalid Diet Guest,29,Patel,cousin,keto,no,bad side and diet,",
  "Rohan Patel,9,Patel,bride,veg,no,child,",
].join("\n");
