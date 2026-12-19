import { useEffect, useId, useMemo, useRef, useState } from "react";
import {
  Accessibility,
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  FileSpreadsheet,
  Flame,
  Loader2,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import type { Guest, Table, Venue } from "../types";

export interface SetupWizardProps {
  open: boolean;
  lang: "en" | "hi";
  initialGuests: Guest[];
  initialTables: Table[];
  initialVenue: Venue;
  onClose: () => void;
  onOpenImport: () => void;
  onOpenGuestManager: () => void;
  onFinishAndSolve: (payload: {
    venue: Venue;
    tables: Table[];
    guests: Guest[];
  }) => void | Promise<void>;
  busy?: boolean;
}

function isTopmostDialog(el: HTMLElement | null): boolean {
  if (!el) return false;
  const dialogs = Array.from(document.querySelectorAll<HTMLElement>('[role="dialog"], [role="alertdialog"]'));
  return dialogs.length > 0 && dialogs[dialogs.length - 1] === el;
}

function buildLayout(opts: {
  widthM: number;
  heightM: number;
  tableCount: number;
  seatsPerTable: number;
  includeReserve: boolean;
  hasAisle: boolean;
  baseVenue: Venue;
}): { venue: Venue; tables: Table[] } {
  const widthM = Math.max(10, Math.min(60, Math.round(opts.widthM)));
  const heightM = Math.max(8, Math.min(45, Math.round(opts.heightM)));
  const mainCount = Math.max(1, Math.min(100, Math.round(opts.tableCount)));
  const seats = Math.max(2, Math.min(20, Math.round(opts.seatsPerTable)));
  const reserveCount = opts.includeReserve ? 2 : 0;
  const totalCount = mainCount + reserveCount;

  const aisleMin = opts.hasAisle ? Number((widthM / 2 - 1.5).toFixed(1)) : widthM / 2;
  const aisleMax = opts.hasAisle ? Number((widthM / 2 + 1.5).toFixed(1)) : widthM / 2;

  const fixtures =
    opts.baseVenue.fixtures.length > 0
      ? opts.baseVenue.fixtures.map((f) => ({
          ...f,
          x: Math.max(0.5, Math.min(widthM - 0.5, f.x)),
          y: Math.max(0.5, Math.min(heightM - 0.5, f.y)),
        }))
      : [
          { id: "H1", type: "heater" as const, x: 4, y: 3, weight: 8, enabled: true, label: "Heater 1" },
          { id: "H2", type: "heater" as const, x: widthM - 4, y: 3, weight: 8, enabled: true, label: "Heater 2" },
          { id: "D1", type: "door" as const, x: widthM / 2, y: heightM - 0.5, weight: 5, enabled: true, label: "Main Door" },
        ];

  const venue: Venue = {
    ...opts.baseVenue,
    width_m: widthM,
    height_m: heightM,
    aisle_x_min: aisleMin,
    aisle_x_max: aisleMax,
    fixtures,
  };

  const cols = Math.max(2, Math.ceil(Math.sqrt(totalCount * (widthM / heightM))));
  const rows = Math.max(1, Math.ceil(totalCount / cols));
  const tables: Table[] = [];

  for (let i = 0; i < totalCount; i++) {
    const r = Math.floor(i / cols);
    const c = i % cols;
    const xRaw = ((c + 0.5) / cols) * (widthM - 3) + 1.5;
    const y = Number((((r + 0.5) / rows) * (heightM - 3.5) + 1.8).toFixed(2));
    let x = xRaw;
    if (opts.hasAisle && x > aisleMin - 0.8 && x < aisleMax + 0.8) {
      x = x < widthM / 2 ? Math.max(1.2, aisleMin - 1.1) : Math.min(widthM - 1.2, aisleMax + 1.1);
    }
    x = Number(x.toFixed(2));
    const nearAisle = opts.hasAisle && Math.abs(x - widthM / 2) <= 3.6;
    const isReserve = i >= mainCount;
    const id = `T${String(i + 1).padStart(2, "0")}`;

    let warmth = 0;
    for (const f of fixtures) {
      if (!f.enabled) continue;
      const w = f.weight ?? (f.type === "heater" ? 8 : f.type === "door" ? 5 : 3);
      const d2 = (x - f.x) ** 2 + (y - f.y) ** 2;
      warmth += (f.type === "heater" ? w : -w) / (1 + d2);
    }
    const zone = warmth >= 1.2 ? "warm" : warmth <= -0.5 ? "draughty" : "neutral";

    tables.push({
      id,
      x,
      y,
      capacity: seats,
      accessible: nearAisle && !isReserve,
      near_aisle: nearAisle,
      warmth: Number(warmth.toFixed(3)),
      zone,
      label: isReserve ? `${id} (Reserve)` : id,
    });
  }
  return { venue, tables };
}

export function SetupWizard({
  open,
  lang,
  initialGuests,
  initialTables,
  initialVenue,
  onClose,
  onOpenImport,
  onOpenGuestManager,
  onFinishAndSolve,
  busy = false,
}: SetupWizardProps) {
  const isHi = lang === "hi";
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const [step, setStep] = useState(0);
  const [hallDirty, setHallDirty] = useState(false);

  const regularInitial = useMemo(
    () => initialTables.filter((t) => !/reserve/i.test(t.label)),
    [initialTables]
  );

  const [widthM, setWidthM] = useState(initialVenue.width_m || 24);
  const [heightM, setHeightM] = useState(initialVenue.height_m || 18);
  const [tableCount, setTableCount] = useState(regularInitial.length || 40);
  const [seatsPerTable, setSeatsPerTable] = useState(regularInitial[0]?.capacity || 10);
  const [includeReserve, setIncludeReserve] = useState(
    initialTables.length > regularInitial.length || initialTables.length === 0
  );
  const [hasAisle, setHasAisle] = useState(initialVenue.aisle_x_max > initialVenue.aisle_x_min);

  const prevOpenRef = useRef(false);

  useEffect(() => {
    const justOpened = open && !prevOpenRef.current;
    prevOpenRef.current = open;
    if (!justOpened) return;
    setStep(0);
    setHallDirty(false);
    setWidthM(initialVenue.width_m || 24);
    setHeightM(initialVenue.height_m || 18);
    const main = initialTables.filter((t) => !/reserve/i.test(t.label));
    setTableCount(main.length || 40);
    setSeatsPerTable(main[0]?.capacity || 10);
    setIncludeReserve(initialTables.length > main.length || initialTables.length === 0);
    setHasAisle(initialVenue.aisle_x_max > initialVenue.aisle_x_min);
  }, [open, initialVenue, initialTables]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (!isTopmostDialog(dialogRef.current)) return;
      if (e.key === "Escape" && !busy) {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const items = Array.from(
          dialogRef.current.querySelectorAll<HTMLElement>(
            'button:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
        ).filter((el) => el.offsetParent !== null || el === document.activeElement);
        if (items.length === 0) return;
        const first = items[0];
        const last = items[items.length - 1];
        if (e.shiftKey && (document.activeElement === first || !dialogRef.current.contains(document.activeElement))) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && (document.activeElement === last || !dialogRef.current.contains(document.activeElement))) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, busy, onClose]);

  const effectiveLayout = useMemo(() => {
    if (!hallDirty && initialTables.length > 0) {
      return { venue: initialVenue, tables: initialTables };
    }
    return buildLayout({
      widthM,
      heightM,
      tableCount,
      seatsPerTable,
      includeReserve,
      hasAisle,
      baseVenue: initialVenue,
    });
  }, [hallDirty, initialVenue, initialTables, widthM, heightM, tableCount, seatsPerTable, includeReserve, hasAisle]);

  const stats = useMemo(() => {
    const families = new Set(initialGuests.map((g) => g.family_id));
    const elders = initialGuests.filter((g) => g.is_elder || g.age >= 70).length;
    const wc = initialGuests.filter((g) => g.wheelchair).length;
    const minors = initialGuests.filter((g) => g.is_minor || g.age < 18).length;
    const pairSet = new Set<string>();
    const ids = new Set<string>();
    const dupIds: string[] = [];
    const badFeuds: string[] = [];

    for (const g of initialGuests) {
      if (ids.has(g.id)) dupIds.push(g.id);
      ids.add(g.id);
    }
    for (const g of initialGuests) {
      for (const other of g.feud_ids ?? []) {
        if (other === g.id || !ids.has(other)) badFeuds.push(g.name);
        else pairSet.add([g.id, other].sort().join("::"));
      }
    }

    const minorFamNoAdult: string[] = [];
    const byFam = new Map<string, Guest[]>();
    for (const g of initialGuests) {
      const arr = byFam.get(g.family_id) ?? [];
      arr.push(g);
      byFam.set(g.family_id, arr);
    }
    for (const [fid, members] of byFam) {
      const hasMinor = members.some((m) => m.is_minor || m.age < 18);
      const hasGuardian = members.some((m) => !m.is_minor && m.age >= 18 && m.can_be_guardian !== false);
      if (hasMinor && !hasGuardian) minorFamNoAdult.push(fid);
    }

    const totalSeats = effectiveLayout.tables.reduce((acc, t) => acc + t.capacity, 0);
    const neededSeats = initialGuests.length + wc;
    const accessibleSeats = effectiveLayout.tables.filter((t) => t.accessible).reduce((acc, t) => acc + t.capacity, 0);
    const accessibleSlots = effectiveLayout.tables.filter((t) => t.accessible).length * 2;
    const warmSeats = effectiveLayout.tables.filter((t) => t.zone !== "draughty").reduce((acc, t) => acc + t.capacity, 0);

    const issues: string[] = [];
    if (initialGuests.length === 0) {
      issues.push(isHi ? "कम से कम 1 मेहमान जोड़ें।" : "Add or import at least 1 guest to seat.");
    }
    if (neededSeats > totalSeats) {
      issues.push(
        isHi
          ? `सीटें कम हैं: ${neededSeats} चाहिए, ${totalSeats} उपलब्ध।`
          : `Not enough seats: need ${neededSeats} seat-equivalents, hall has ${totalSeats}.`
      );
    }
    if (wc > accessibleSlots) {
      issues.push(
        isHi
          ? `व्हीलचेयर के लिए सुगम मेज़ें कम हैं (${wc} मेहमान, अधिकतम ${accessibleSlots})।`
          : `Need more aisle/accessible tables for ${wc} wheelchair user${wc === 1 ? "" : "s"} (current limit: ${accessibleSlots}).`
      );
    }
    if (elders > warmSeats) {
      issues.push(
        isHi
          ? `गर्म/सामान्य सीटें कम हैं (${elders} बुजुर्ग, ${warmSeats} सीटें)।`
          : `Too few non-draughty seats for ${elders} elders (${warmSeats} available).`
      );
    }
    if (dupIds.length > 0) {
      issues.push(isHi ? `डुप्लिकेट मेहमान ID मिली: ${dupIds.length}` : `Duplicate guest IDs found (${dupIds.length}).`);
    }
    if (minorFamNoAdult.length > 0) {
      issues.push(
        isHi
          ? `बिना अभिभावक के बच्चे वाले परिवार: ${minorFamNoAdult.join(", ")}`
          : `Family with a minor needs an adult guardian: ${minorFamNoAdult.join(", ")}.`
      );
    }
    if (badFeuds.length > 0) {
      issues.push(
        isHi
          ? "कुछ 'अलग रखें' नियम अमान्य मेहमान ID की ओर इशारा करते हैं।"
          : "Some keep-apart links refer to a missing or self guest ID."
      );
    }

    return {
      families: families.size,
      elders,
      wc,
      minors,
      keepApartPairs: pairSet.size,
      totalSeats,
      neededSeats,
      accessibleSeats,
      warmSeats,
      issues,
    };
  }, [initialGuests, effectiveLayout.tables, isHi]);

  if (!open) return null;

  const steps = isHi
    ? ["1 हॉल और मेज़ें", "2 मेहमान", "3 बिठाएं"]
    : ["1 Hall and tables", "2 Guests", "3 Seat them"];

  const fieldStyle: React.CSSProperties = {
    width: "100%",
    minHeight: 44,
    padding: "8px 11px",
    borderRadius: 10,
    border: "1px solid var(--border-strong, #C9B292)",
    background: "#FFFDF9",
    color: "var(--ink, #2C181C)",
    fontSize: "0.92rem",
  };

  const labelStyle: React.CSSProperties = {
    display: "block",
    fontSize: "0.8rem",
    fontWeight: 700,
    color: "var(--maroon-deep, #3E0F1B)",
    marginBottom: 5,
  };

  return (
    <div
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget && !busy) onClose();
      }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1040,
        background: "rgba(38, 10, 17, 0.56)",
        backdropFilter: "blur(3px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        lang={lang}
        style={{
          width: "100%",
          maxWidth: 680,
          maxHeight: "min(90vh, 780px)",
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
          background: "var(--ivory-card, #FFFDF9)",
          borderRadius: 18,
          border: "1.5px solid #D9C3A3",
          boxShadow: "0 24px 60px rgba(38, 10, 17, 0.35)",
          color: "var(--ink, #2C181C)",
        }}
      >
        {/* Header */}
        <div
          style={{
            padding: "16px 20px",
            background: "linear-gradient(135deg, #3E0F1B 0%, #5C1A2A 100%)",
            color: "#FFFDF9",
            borderBottom: "3px solid #E89B1C",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 12,
          }}
        >
          <div>
            <div style={{ fontSize: "0.73rem", fontWeight: 700, color: "#FFE29A", letterSpacing: "0.06em", textTransform: "uppercase" }}>
              {isHi ? "नया विवाह सेटअप" : "Guided Setup"}
            </div>
            <h2
              id={titleId}
              style={{
                margin: "2px 0 0",
                fontFamily: "var(--font-display, Fraunces, Georgia, serif)",
                fontSize: "1.32rem",
                color: "#FFFDF9",
              }}
            >
              {isHi ? "अपनी शादी तैयार करें" : "Set up your seating plan"}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={busy}
            aria-label={isHi ? "सेटअप बंद करें" : "Close setup wizard"}
            style={{
              minWidth: 44,
              minHeight: 44,
              borderRadius: 999,
              border: "1px solid rgba(255, 253, 249, 0.3)",
              background: "rgba(255, 253, 249, 0.12)",
              color: "#FFFDF9",
              display: "grid",
              placeItems: "center",
              cursor: busy ? "not-allowed" : "pointer",
            }}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        {/* Step progress bar */}
        <div
          role="tablist"
          aria-label={isHi ? "सेटअप चरण" : "Setup steps"}
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
            gap: 6,
            padding: "10px 16px",
            background: "var(--ivory-warm, #F4EBDC)",
            borderBottom: "1px solid var(--border, #E1D1BC)",
          }}
        >
          {steps.map((label, idx) => {
            const active = idx === step;
            const done = idx < step;
            return (
              <button
                key={label}
                type="button"
                role="tab"
                aria-selected={active}
                disabled={busy}
                onClick={() => setStep(idx)}
                style={{
                  minHeight: 44,
                  padding: "6px 8px",
                  borderRadius: 10,
                  border: active
                    ? "1.5px solid #5C1A2A"
                    : done
                      ? "1px solid #5E9E84"
                      : "1px solid #D9C4AA",
                  background: active ? "#5C1A2A" : done ? "#E7F2ED" : "#FFFDF9",
                  color: active ? "#FFFDF9" : done ? "#133C2C" : "#4E353A",
                  fontSize: "0.8rem",
                  fontWeight: 700,
                  cursor: busy ? "not-allowed" : "pointer",
                }}
              >
                {label}
              </button>
            );
          })}
        </div>

        {/* Body */}
        <div style={{ flex: 1, overflowY: "auto", padding: "18px 20px", display: "flex", flexDirection: "column", gap: 14 }}>
          {step === 0 && (
            <>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--ink-secondary, #4E353A)" }}>
                {isHi
                  ? "हॉल का आकार और मेज़ें चुनें। पहले से 400 मेहमानों के लिए सही डिफ़ॉल्ट भरे हुए हैं।"
                  : "Confirm your hall size and table count. Sensible defaults for 400 guests are already filled in."}
              </p>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))", gap: 12 }}>
                <div>
                  <label htmlFor="wiz-width" style={labelStyle}>
                    {isHi ? "चौड़ाई (मीटर)" : "Hall width (m)"}
                  </label>
                  <input
                    id="wiz-width"
                    type="number"
                    min={10}
                    max={60}
                    value={widthM}
                    onChange={(e) => {
                      setHallDirty(true);
                      setWidthM(Number(e.target.value));
                    }}
                    style={fieldStyle}
                  />
                </div>
                <div>
                  <label htmlFor="wiz-height" style={labelStyle}>
                    {isHi ? "लंबाई (मीटर)" : "Hall length (m)"}
                  </label>
                  <input
                    id="wiz-height"
                    type="number"
                    min={8}
                    max={45}
                    value={heightM}
                    onChange={(e) => {
                      setHallDirty(true);
                      setHeightM(Number(e.target.value));
                    }}
                    style={fieldStyle}
                  />
                </div>
                <div>
                  <label htmlFor="wiz-tables" style={labelStyle}>
                    {isHi ? "मुख्य मेज़ें" : "Main tables"}
                  </label>
                  <input
                    id="wiz-tables"
                    type="number"
                    min={1}
                    max={100}
                    value={tableCount}
                    onChange={(e) => {
                      setHallDirty(true);
                      setTableCount(Number(e.target.value));
                    }}
                    style={fieldStyle}
                  />
                </div>
                <div>
                  <label htmlFor="wiz-seats" style={labelStyle}>
                    {isHi ? "प्रति मेज़ सीटें" : "Seats per table"}
                  </label>
                  <input
                    id="wiz-seats"
                    type="number"
                    min={2}
                    max={20}
                    value={seatsPerTable}
                    onChange={(e) => {
                      setHallDirty(true);
                      setSeatsPerTable(Number(e.target.value));
                    }}
                    style={fieldStyle}
                  />
                </div>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 10 }}>
                <label
                  htmlFor="wiz-reserve"
                  style={{
                    minHeight: 48,
                    padding: "10px 12px",
                    borderRadius: 12,
                    border: includeReserve ? "1.5px solid #B86F00" : "1px solid #D9C4AA",
                    background: includeReserve ? "#FDF3DF" : "#FBF6EE",
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    cursor: "pointer",
                    fontSize: "0.86rem",
                    fontWeight: 600,
                  }}
                >
                  <input
                    id="wiz-reserve"
                    type="checkbox"
                    checked={includeReserve}
                    onChange={(e) => {
                      setHallDirty(true);
                      setIncludeReserve(e.target.checked);
                    }}
                    style={{ width: 18, height: 18, accentColor: "#5C1A2A" }}
                  />
                  {isHi ? "+2 रिज़र्व मेज़ें जोड़ें (देर से RSVP के लिए)" : "Add 2 reserve tables (for late RSVPs)"}
                </label>

                <label
                  htmlFor="wiz-aisle"
                  style={{
                    minHeight: 48,
                    padding: "10px 12px",
                    borderRadius: 12,
                    border: hasAisle ? "1.5px solid #1E523F" : "1px solid #D9C4AA",
                    background: hasAisle ? "#E7F2ED" : "#FBF6EE",
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    cursor: "pointer",
                    fontSize: "0.86rem",
                    fontWeight: 600,
                  }}
                >
                  <input
                    id="wiz-aisle"
                    type="checkbox"
                    checked={hasAisle}
                    onChange={(e) => {
                      setHallDirty(true);
                      setHasAisle(e.target.checked);
                    }}
                    style={{ width: 18, height: 18, accentColor: "#5C1A2A" }}
                  />
                  <Accessibility size={16} aria-hidden="true" />
                  {isHi ? "बीच में सुगम व्हीलचेयर रास्ता" : "Accessible center aisle"}
                </label>
              </div>

              <div
                style={{
                  padding: "10px 12px",
                  borderRadius: 10,
                  background: "var(--ivory, #FBF6EE)",
                  border: "1px solid var(--border, #E1D1BC)",
                  fontSize: "0.85rem",
                  color: "var(--ink-secondary, #4E353A)",
                }}
              >
                <strong>
                  {effectiveLayout.tables.length} {isHi ? "मेज़ें" : "tables"} · {stats.totalSeats}{" "}
                  {isHi ? "कुल सीटें" : "total seats"}
                </strong>{" "}
                · {effectiveLayout.venue.width_m}×{effectiveLayout.venue.height_m}m
              </div>
            </>
          )}

          {step === 1 && (
            <>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--ink-secondary, #4E353A)" }}>
                {isHi
                  ? "अपनी CSV सूची इम्पोर्ट करें या सीधे मेहमान जोड़ें / बदलें। आप कभी भी वापस आ सकते हैं।"
                  : "Import a CSV spreadsheet or add guests one by one. Bad rows are flagged clearly and skipped safely."}
              </p>

              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(125px, 1fr))",
                  gap: 10,
                }}
              >
                {[
                  { label: isHi ? "मेहमान" : "Guests", val: initialGuests.length, icon: Users },
                  { label: isHi ? "परिवार" : "Families", val: stats.families, icon: Users },
                  { label: isHi ? "बुजुर्ग" : "Elders", val: stats.elders, icon: Flame },
                  { label: isHi ? "व्हीलचेयर" : "Wheelchairs", val: stats.wc, icon: Accessibility },
                ].map(({ label, val, icon: Icon }) => (
                  <div
                    key={label}
                    style={{
                      padding: "10px 12px",
                      borderRadius: 12,
                      border: "1px solid var(--border, #E1D1BC)",
                      background: "var(--ivory, #FBF6EE)",
                    }}
                  >
                    <div style={{ display: "flex", alignItems: "center", gap: 5, fontSize: "0.75rem", fontWeight: 700, color: "var(--ink-muted, #5F474B)" }}>
                      <Icon size={14} aria-hidden="true" />
                      {label}
                    </div>
                    <div style={{ fontSize: "1.35rem", fontWeight: 700, fontFamily: "var(--font-display, Fraunces, Georgia, serif)", color: "var(--maroon-deep, #3E0F1B)" }}>
                      {val}
                    </div>
                  </div>
                ))}
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 12 }}>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={onOpenImport}
                  style={{ minHeight: 52, padding: "10px 16px", whiteSpace: "normal" }}
                >
                  <FileSpreadsheet size={18} aria-hidden="true" />
                  {isHi ? "CSV से मेहमान इम्पोर्ट करें" : "Import guests from CSV"}
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={onOpenGuestManager}
                  style={{ minHeight: 52, padding: "10px 16px", whiteSpace: "normal" }}
                >
                  <Users size={18} aria-hidden="true" />
                  {isHi ? "मेहमान जोड़ें या बदलें" : "Add / edit guests & rules"}
                </button>
              </div>

              {stats.keepApartPairs > 0 && (
                <div style={{ fontSize: "0.84rem", color: "var(--ink-secondary, #4E353A)" }}>
                  {isHi
                    ? `अलग रखने के नियम सक्रिय: ${stats.keepApartPairs} जोड़ियाँ`
                    : `Keep-apart links ready: ${stats.keepApartPairs} pair${stats.keepApartPairs === 1 ? "" : "s"}`}
                </div>
              )}
            </>
          )}

          {step === 2 && (
            <>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--ink-secondary, #4E353A)" }}>
                {isHi
                  ? "बिठाने से पहले नियमों की त्वरित जांच देख लें:"
                  : "Quick check before we build your seating options:"}
              </p>

              <div
                style={{
                  padding: "12px 14px",
                  borderRadius: 12,
                  background: "var(--ivory, #FBF6EE)",
                  border: "1px solid var(--border, #E1D1BC)",
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))",
                  gap: 8,
                  fontSize: "0.85rem",
                }}
              >
                <div>
                  <strong>{isHi ? "मेहमान:" : "Guests:"}</strong> {initialGuests.length} ({stats.neededSeats}{" "}
                  {isHi ? "सीट-समतुल्य" : "seat-eq."})
                </div>
                <div>
                  <strong>{isHi ? "हॉल क्षमता:" : "Hall seats:"}</strong> {stats.totalSeats} (
                  {effectiveLayout.tables.length} {isHi ? "मेज़ें" : "tables"})
                </div>
                <div>
                  <strong>{isHi ? "बुजुर्ग:" : "Elders:"}</strong> {stats.elders} / {stats.warmSeats}{" "}
                  {isHi ? "गर्म-सामान्य" : "non-draughty"}
                </div>
                <div>
                  <strong>{isHi ? "व्हीलचेयर:" : "Wheelchairs:"}</strong> {stats.wc} ({stats.accessibleSeats}{" "}
                  {isHi ? "सुगम सीटें" : "aisle seats"})
                </div>
              </div>

              {stats.issues.length === 0 ? (
                <div
                  role="status"
                  style={{
                    padding: "12px 14px",
                    borderRadius: 12,
                    background: "#E7F2ED",
                    border: "1px solid #5E9E84",
                    color: "#133C2C",
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    fontSize: "0.88rem",
                    fontWeight: 600,
                  }}
                >
                  <CheckCircle2 size={18} aria-hidden="true" style={{ flexShrink: 0 }} />
                  {isHi
                    ? "सब तैयार है! 3 सीटिंग विकल्प बनाने के लिए नीचे क्लिक करें।"
                    : "All clear! Ready to generate 3 seating plans for your guests."}
                </div>
              ) : (
                <div
                  role="alert"
                  style={{
                    padding: "12px 14px",
                    borderRadius: 12,
                    background: "#FCECE6",
                    border: "1px solid #C84B28",
                    color: "#5A1D0D",
                    display: "flex",
                    flexDirection: "column",
                    gap: 8,
                    fontSize: "0.85rem",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: 7, fontWeight: 700 }}>
                    <AlertTriangle size={17} aria-hidden="true" />
                    {isHi ? "पहले ये बातें ठीक करें:" : "Heads up before seating:"}
                  </div>
                  <ul style={{ margin: 0, paddingLeft: 20 }}>
                    {stats.issues.map((msg) => (
                      <li key={msg}>{msg}</li>
                    ))}
                  </ul>
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 4 }}>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => setStep(0)}
                      style={{ minHeight: 44, padding: "0 12px" }}
                    >
                      {isHi ? "मेज़ें बदलें" : "Adjust hall"}
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={onOpenGuestManager}
                      style={{ minHeight: 44, padding: "0 12px" }}
                    >
                      {isHi ? "मेहमान संपादित करें" : "Edit guests"}
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>

        {/* Footer */}
        <div
          style={{
            padding: "12px 20px 14px",
            borderTop: "1px solid var(--border, #E1D1BC)",
            background: "var(--ivory, #FBF6EE)",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 10,
            flexWrap: "wrap",
          }}
        >
          <button
            type="button"
            className="btn btn-secondary"
            disabled={busy}
            onClick={() => {
              if (step === 0) onClose();
              else setStep(step - 1);
            }}
            style={{ minHeight: 44, padding: "0 14px" }}
          >
            {step > 0 && <ChevronLeft size={16} aria-hidden="true" />}
            {step === 0 ? (isHi ? "रद्द करें" : "Cancel") : isHi ? "पीछे" : "Back"}
          </button>

          {step < 2 ? (
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy}
              onClick={() => setStep(step + 1)}
              style={{ minHeight: 44, padding: "0 18px" }}
            >
              {isHi ? "आगे" : "Next"}
              <ChevronRight size={16} aria-hidden="true" />
            </button>
          ) : (
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy || initialGuests.length === 0}
              onClick={() =>
                onFinishAndSolve({
                  venue: effectiveLayout.venue,
                  tables: effectiveLayout.tables,
                  guests: initialGuests,
                })
              }
              style={{ minHeight: 44, padding: "0 18px" }}
            >
              {busy ? (
                <Loader2 size={17} className="spinner" aria-hidden="true" />
              ) : (
                <Sparkles size={17} aria-hidden="true" />
              )}
              {busy
                ? isHi
                  ? "योजना बन रही है..."
                  : "Seating guests..."
                : isHi
                  ? "मेहमान बिठाएं"
                  : "Finish & Seat Guests"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
