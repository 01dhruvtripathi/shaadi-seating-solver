import { useEffect, useId, useMemo, useRef } from "react";
import { Accessibility, Flame, Printer, Snowflake, Thermometer, X } from "lucide-react";
import type { Guest, Table } from "../types";
import { formatTableDisplay } from "../utils/ceremonyNames";

export interface PlaceCardsPreviewModalProps {
  open: boolean;
  lang: "en" | "hi";
  tables: Table[];
  guests: Guest[];
  assignment: Record<string, string>;
  eventName: string;
  useCeremonyNames?: boolean;
  onClose: () => void;
  onPrint: () => void;
}

function zoneMeta(zone: Table["zone"], isHi: boolean) {
  if (zone === "warm") {
    return {
      label: isHi ? "गर्म मेज़" : "Warm spot",
      bg: "#FCECE6",
      border: "#D89A84",
      ink: "#6E220D",
      Icon: Flame,
    };
  }
  if (zone === "draughty") {
    return {
      label: isHi ? "ठंडी / दरवाज़े के पास" : "Draughty spot",
      bg: "#E8EFF4",
      border: "#9FB7C9",
      ink: "#1E3A4F",
      Icon: Snowflake,
    };
  }
  return {
    label: isHi ? "सामान्य" : "Comfortable",
    bg: "#F4EBDC",
    border: "#C9B292",
    ink: "#4A3136",
    Icon: Thermometer,
  };
}

export function PlaceCardsPreviewModal({
  open,
  lang,
  tables,
  guests,
  assignment,
  eventName,
  useCeremonyNames = false,
  onClose,
  onPrint,
}: PlaceCardsPreviewModalProps) {
  const isHi = lang === "hi";
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const printBtnRef = useRef<HTMLButtonElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const timer = window.setTimeout(() => printBtnRef.current?.focus(), 15);
    return () => {
      window.clearTimeout(timer);
      const prev = prevFocusRef.current;
      if (prev && prev.isConnected) prev.focus();
      prevFocusRef.current = null;
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const items = Array.from(
          dialogRef.current.querySelectorAll<HTMLElement>(
            'button:not([disabled]), [tabindex]:not([tabindex="-1"])'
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
  }, [open, onClose]);

  const cards = useMemo(() => {
    const byTable = new Map<string, Guest[]>();
    for (const g of guests) {
      const tid = assignment[g.id];
      if (!tid) continue;
      const list = byTable.get(tid) ?? [];
      list.push(g);
      byTable.set(tid, list);
    }
    return tables
      .map((table) => ({
        table,
        seated: byTable.get(table.id) ?? [],
      }))
      .filter((entry) => entry.seated.length > 0);
  }, [tables, guests, assignment]);

  if (!open) return null;

  return (
    <div
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1110,
        background: "rgba(38, 10, 17, 0.6)",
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
          maxWidth: 920,
          maxHeight: "min(90vh, 840px)",
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
          background: "var(--ivory-card, #FFFDF9)",
          borderRadius: 18,
          border: "1.5px solid #D9C3A3",
          boxShadow: "0 24px 60px rgba(38, 10, 17, 0.36)",
          color: "var(--ink, #2C181C)",
        }}
      >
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
          <div style={{ minWidth: 0 }}>
            <div style={{ fontSize: "0.73rem", fontWeight: 700, color: "#FFE29A", letterSpacing: "0.05em", textTransform: "uppercase" }}>
              {isHi ? "प्रिंट पूर्वावलोकन" : "Print Preview"}
            </div>
            <h2
              id={titleId}
              style={{
                margin: "2px 0 0",
                fontFamily: "var(--font-display, Fraunces, Georgia, serif)",
                fontSize: "1.28rem",
                color: "#FFFDF9",
              }}
            >
              {isHi
                ? `मेज़ प्लेस कार्ड (${cards.length} मेज़ें)`
                : `Table Place Cards (${cards.length} tables)`}
            </h2>
            <p style={{ margin: "2px 0 0", fontSize: "0.82rem", color: "#F6E7D0" }}>
              {eventName}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={isHi ? "प्लेस कार्ड पूर्वावलोकन बंद करें" : "Close place cards preview"}
            style={{
              minWidth: 44,
              minHeight: 44,
              borderRadius: 999,
              border: "1px solid rgba(255, 253, 249, 0.3)",
              background: "rgba(255, 253, 249, 0.12)",
              color: "#FFFDF9",
              display: "grid",
              placeItems: "center",
              cursor: "pointer",
              flexShrink: 0,
            }}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        <div
          tabIndex={0}
          role="region"
          aria-label={isHi ? "प्लेस कार्ड सूची" : "Place cards list"}
          style={{ flex: 1, overflowY: "auto", padding: "18px 20px", background: "var(--ivory, #FBF6EE)" }}
        >
          {cards.length === 0 ? (
            <p style={{ margin: 0, fontSize: "0.92rem", color: "var(--ink-secondary, #4E353A)" }}>
              {isHi
                ? "प्लेस कार्ड देखने के लिए पहले मेहमानों को बिठाएं।"
                : "Seat your guests first to preview printable place cards."}
            </p>
          ) : (
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fill, minmax(240px, 1fr))",
                gap: 12,
              }}
            >
              {cards.map(({ table, seated }) => {
                const zm = zoneMeta(table.zone, isHi);
                const ZoneIcon = zm.Icon;
                return (
                  <article
                    key={table.id}
                    style={{
                      background: "#FFFDF9",
                      border: "1.5px solid #D9C3A3",
                      borderTop: "4px solid #5C1A2A",
                      borderRadius: 12,
                      padding: "12px 13px",
                      display: "flex",
                      flexDirection: "column",
                      gap: 8,
                    }}
                  >
                    <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 6 }}>
                      <div>
                        <div
                          style={{
                            fontFamily: "var(--font-display, Fraunces, Georgia, serif)",
                            fontSize: "1.06rem",
                            fontWeight: 700,
                            color: "#3E0F1B",
                          }}
                        >
                          {formatTableDisplay(table, useCeremonyNames)}
                        </div>
                        <div style={{ fontSize: "0.74rem", color: "#5F474B" }}>
                          {seated.length} {isHi ? "मेहमान" : seated.length === 1 ? "guest" : "guests"} · {table.capacity}{" "}
                          {isHi ? "सीटें" : "seats"}
                          {table.near_aisle ? (isHi ? " · गलियारे के पास" : " · Near aisle") : ""}
                        </div>
                      </div>
                      <span
                        style={{
                          display: "inline-flex",
                          alignItems: "center",
                          gap: 4,
                          padding: "3px 8px",
                          borderRadius: 999,
                          background: zm.bg,
                          border: `1px solid ${zm.border}`,
                          color: zm.ink,
                          fontSize: "0.7rem",
                          fontWeight: 700,
                          whiteSpace: "nowrap",
                        }}
                      >
                        <ZoneIcon size={12} aria-hidden="true" />
                        {zm.label}
                      </span>
                    </div>

                    {table.accessible && (
                      <div
                        style={{
                          display: "inline-flex",
                          alignItems: "center",
                          gap: 5,
                          width: "fit-content",
                          padding: "2px 8px",
                          borderRadius: 999,
                          background: "#E7F2ED",
                          border: "1px solid #5E9E84",
                          color: "#133C2C",
                          fontSize: "0.7rem",
                          fontWeight: 700,
                        }}
                      >
                        <Accessibility size={12} aria-hidden="true" />
                        {isHi ? "व्हीलचेयर सुगम" : "Accessible aisle"}
                      </div>
                    )}

                    <ul
                      style={{
                        margin: 0,
                        paddingLeft: 16,
                        display: "flex",
                        flexDirection: "column",
                        gap: 2,
                        fontSize: "0.81rem",
                        color: "#2C181C",
                        lineHeight: 1.4,
                      }}
                    >
                      {seated.map((g) => {
                        const notes: string[] = [];
                        if (table.zone === "warm" && (g.is_elder || g.age >= 70)) {
                          notes.push(isHi ? "गर्म सीट" : "Warm seat");
                        }
                        if (table.near_aisle) {
                          notes.push(isHi ? "गलियारे के पास" : "Near aisle");
                        }
                        if (g.wheelchair) {
                          notes.push(isHi ? "व्हीलचेयर जगह" : "Wheelchair space");
                        }
                        return (
                          <li key={g.id}>
                            <span>{g.name}</span>
                            {g.wheelchair ? " (WC)" : ""}
                            {g.is_elder || g.age >= 70 ? " ★" : ""}
                            {notes.length > 0 && (
                              <span style={{ display: "block", fontSize: "0.7rem", color: "#4E353A" }}>
                                {notes.join(" · ")}
                              </span>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  </article>
                );
              })}
            </div>
          )}
        </div>

        <div
          style={{
            padding: "12px 20px 14px",
            borderTop: "1px solid var(--border, #E1D1BC)",
            background: "#FFFDF9",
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
            onClick={onClose}
            style={{ minHeight: 44, padding: "0 16px" }}
          >
            {isHi ? "बंद करें" : "Close"}
          </button>
          <button
            ref={printBtnRef}
            type="button"
            className="btn btn-primary"
            disabled={cards.length === 0}
            onClick={onPrint}
            style={{ minHeight: 44, padding: "0 18px" }}
          >
            <Printer size={17} aria-hidden="true" />
            {isHi ? "अभी प्रिंट करें" : "Print now"}
          </button>
        </div>
      </div>
    </div>
  );
}
