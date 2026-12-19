import type { CSSProperties, ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Flame, Info, Wrench, Zap } from "lucide-react";
import type { ConflictFix, ConflictPanelProps } from "../types";

function humanizeKind(kind: string): string {
  switch (kind) {
    case "elder_draughty":
      return "Elders · Non-Draughty Seats";
    case "elder_warm":
      return "Elders · Warm Zone Seats";
    case "wheelchair_slots":
      return "Wheelchair Accessible Slots";
    case "capacity":
      return "Total Hall Capacity";
    case "feud":
      return "Feud Separation";
    case "minor_without_guardian":
      return "Minor Guardians";
    case "frozen_conflict":
      return "Frozen Card Conflict";
    default:
      return kind.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  }
}

function highlightNumbers(text: string): ReactNode[] {
  const parts = text.split(/(\d+)/g);
  return parts.map((part, idx) => {
    if (/^\d+$/.test(part)) {
      return (
        <strong
          key={`num-${idx}`}
          style={{
            fontWeight: 800,
            color: "var(--maroon-deep, #3E0F1B)",
            background: "rgba(232, 155, 28, 0.2)",
            padding: "0 4px",
            borderRadius: 4,
            fontVariantNumeric: "tabular-nums",
          }}
        >
          {part}
        </strong>
      );
    }
    return <span key={`txt-${idx}`}>{part}</span>;
  });
}

function isHeaterEnableFix(fix: ConflictFix): boolean {
  if (fix.action_type !== "add_heater") return false;
  const hay = `${fix.id} ${fix.title} ${fix.description}`.toLowerCase();
  const hasEnableParam =
    Boolean(fix.params?.enable_heater_ids) ||
    Boolean(fix.params?.heater_ids) ||
    fix.params?.action === "enable_heaters";
  return hasEnableParam || hay.includes("reenable") || hay.includes("re-enable") || hay.includes("turn ") || hay.includes("enable");
}

const cardStyle: CSSProperties = {
  background: "linear-gradient(180deg, #FFF7EC 0%, #FFFDF9 100%)",
  border: "1.5px solid #D99B72",
  borderLeft: "5px solid var(--maroon, #5C1A2A)",
  borderRadius: 14,
  padding: 18,
  boxShadow: "0 10px 26px rgba(92, 26, 42, 0.1)",
  fontFamily: "var(--font-sans, 'Plus Jakarta Sans', system-ui, sans-serif)",
  color: "#2C1418",
  minWidth: 0,
  maxWidth: "100%",
  boxSizing: "border-box",
};

export function ConflictPanel({ conflict, onApplyBaseline, scenario }: ConflictPanelProps) {
  if (conflict.feasible) {
    return (
      <section
        aria-label="Feasibility status"
        style={{
          background: "#EDF6F0",
          border: "1px solid #B6D8C0",
          borderLeft: "5px solid #226B46",
          borderRadius: 14,
          padding: 16,
          color: "#1B4B32",
          fontFamily: "var(--font-sans, 'Plus Jakarta Sans', system-ui, sans-serif)",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700, fontSize: 14 }}>
          <CheckCircle2 size={16} aria-hidden="true" />
          All Hard Constraints Satisfied
        </div>
        <p style={{ margin: "6px 0 0", fontSize: 12.5, lineHeight: 1.45 }}>{conflict.summary}</p>
      </section>
    );
  }

  // Decide which single fix card displays the one-click "Turn Heaters On" button
  let primaryHeaterFixId: string | null = null;
  if (scenario === "heater_off") {
    const matched = conflict.fixes.find(isHeaterEnableFix) ?? conflict.fixes.find((f) => f.action_type === "add_heater");
    primaryHeaterFixId = matched?.id ?? null;
  }

  return (
    <section aria-label="Infeasible conflict diagnostics" style={cardStyle}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
          <div
            style={{
              width: 34,
              height: 34,
              borderRadius: 10,
              background: "var(--maroon, #5C1A2A)",
              color: "var(--marigold-bright, #F5B841)",
              display: "inline-flex",
              alignItems: "center",
              justifyContent: "center",
              flexShrink: 0,
            }}
          >
            <AlertTriangle size={18} aria-hidden="true" />
          </div>
          <div>
            <div
              style={{
                fontSize: 10.5,
                fontWeight: 800,
                letterSpacing: "0.09em",
                textTransform: "uppercase",
                color: "var(--maroon, #5C1A2A)",
              }}
            >
              Constraint Conflict Diagnostic
            </div>
            <h2
              style={{
                margin: 0,
                fontFamily: "var(--font-display, 'Playfair Display', Georgia, serif)",
                fontSize: 20,
                lineHeight: 1.2,
                color: "var(--maroon-deep, #3E0F1B)",
              }}
            >
              Infeasible Seating Plan
            </h2>
          </div>
        </div>
        <span
          style={{
            padding: "4px 10px",
            borderRadius: 999,
            background: "var(--maroon, #5C1A2A)",
            color: "#FFFDF9",
            fontSize: 12,
            fontWeight: 700,
            fontVariantNumeric: "tabular-nums",
            whiteSpace: "nowrap",
          }}
        >
          {conflict.hard_violations} hard violation{conflict.hard_violations === 1 ? "" : "s"}
        </span>
      </div>

      {/* Prominent Summary */}
      <div
        role="status"
        aria-live="polite"
        style={{
          marginTop: 12,
          padding: "11px 13px",
          borderRadius: 10,
          background: "#FFFDF9",
          border: "1px solid #E9C8B0",
          fontSize: 13.5,
          lineHeight: 1.5,
          color: "#3A1720",
        }}
      >
        {highlightNumbers(conflict.summary)}
      </div>

      {/* Numeric Shortage Bars */}
      {conflict.conflicts.length > 0 ? (
        <div style={{ marginTop: 14, display: "flex", flexDirection: "column", gap: 9 }}>
          <div
            style={{
              fontSize: 11,
              fontWeight: 800,
              letterSpacing: "0.08em",
              textTransform: "uppercase",
              color: "#6C3B31",
            }}
          >
            Capacity &amp; Rule Shortages
          </div>
          {conflict.conflicts.map((item, idx) => {
            const pct =
              item.required > 0 ? Math.min(100, Math.round((item.available / item.required) * 100)) : 100;
            const isDeficit = item.deficit > 0;
            return (
              <div
                key={`${item.kind}-${idx}`}
                style={{
                  padding: "10px 12px",
                  borderRadius: 10,
                  background: "#FBF5EB",
                  border: `1px solid ${isDeficit ? "#E4B5A7" : "#DFCEB7"}`,
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 8,
                    flexWrap: "wrap",
                  }}
                >
                  <span style={{ fontSize: 12.5, fontWeight: 700, color: "#3B1820" }}>
                    {humanizeKind(item.kind)}
                  </span>
                  <span
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 4,
                      fontSize: 11,
                      fontWeight: 800,
                      padding: "2px 8px",
                      borderRadius: 999,
                      background: isDeficit ? "#F8E0E4" : "#F3EBDC",
                      color: isDeficit ? "#7B1528" : "#5C433A",
                      border: `1px solid ${isDeficit ? "#DFABB5" : "#DEC8A9"}`,
                      fontVariantNumeric: "tabular-nums",
                    }}
                  >
                    {isDeficit ? (
                      <AlertTriangle size={11} aria-hidden="true" />
                    ) : (
                      <Info size={11} aria-hidden="true" />
                    )}
                    {isDeficit ? `Deficit: ${item.deficit}` : "Advisory"}
                  </span>
                </div>

                {/* Bar */}
                <div
                  role="progressbar"
                  aria-valuenow={item.available}
                  aria-valuemin={0}
                  aria-valuemax={Math.max(item.required, item.available, 1)}
                  aria-label={`${humanizeKind(item.kind)}: ${item.available} available out of ${item.required} required`}
                  style={{
                    marginTop: 7,
                    height: 8,
                    borderRadius: 999,
                    background: isDeficit ? "#EBD0D5" : "#E5D8C5",
                    overflow: "hidden",
                  }}
                >
                  <div
                    style={{
                      width: `${Math.max(item.available > 0 ? 6 : 0, pct)}%`,
                      height: "100%",
                      borderRadius: 999,
                      background: isDeficit ? "#8F4E00" : "#226B46",
                      transition: "width 280ms ease",
                    }}
                  />
                </div>

                <div
                  style={{
                    marginTop: 5,
                    display: "flex",
                    gap: 12,
                    fontSize: 11.5,
                    fontWeight: 600,
                    color: "#603C36",
                    fontVariantNumeric: "tabular-nums",
                    flexWrap: "wrap",
                  }}
                >
                  <span>Required: {item.required}</span>
                  <span>Available: {item.available}</span>
                  <span>Deficit: {item.deficit}</span>
                </div>
                <p style={{ margin: "5px 0 0", fontSize: 12, lineHeight: 1.4, color: "#4D322E" }}>
                  {item.message}
                </p>
              </div>
            );
          })}
        </div>
      ) : null}

      {/* Ranked Fix Cards */}
      {conflict.fixes.length > 0 ? (
        <div style={{ marginTop: 16 }}>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 6,
              fontSize: 11,
              fontWeight: 800,
              letterSpacing: "0.08em",
              textTransform: "uppercase",
              color: "#6C3B31",
              marginBottom: 8,
            }}
          >
            <Wrench size={13} aria-hidden="true" />
            Ranked Deterministic Fixes ({conflict.fixes.length})
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 9 }}>
            {conflict.fixes.map((fix, idx) => {
              const showTurnHeatersOn =
                scenario === "heater_off" && primaryHeaterFixId === fix.id;
              return (
                <div
                  key={fix.id}
                  style={{
                    padding: 12,
                    borderRadius: 11,
                    background: showTurnHeatersOn ? "#FFF6E3" : "#FFFDF9",
                    border: showTurnHeatersOn ? "1.5px solid #E5A022" : "1px solid #E2CEB4",
                    transition: "border-color 150ms ease, box-shadow 150ms ease",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "flex-start", gap: 9 }}>
                    <span
                      style={{
                        flexShrink: 0,
                        width: 24,
                        height: 24,
                        borderRadius: 999,
                        background: idx === 0 ? "var(--maroon, #5C1A2A)" : "#EFE3D0",
                        color: idx === 0 ? "#FFFDF9" : "#4A2A20",
                        fontSize: 11.5,
                        fontWeight: 800,
                        display: "inline-flex",
                        alignItems: "center",
                        justifyContent: "center",
                        fontVariantNumeric: "tabular-nums",
                        marginTop: 1,
                      }}
                    >
                      #{idx + 1}
                    </span>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div
                        style={{
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                          gap: 8,
                          flexWrap: "wrap",
                        }}
                      >
                        <strong style={{ fontSize: 13.5, color: "#34131B" }}>{fix.title}</strong>
                        <span
                          style={{
                            padding: "2px 8px",
                            borderRadius: 999,
                            background: "#E6F4EC",
                            color: "#1B5E3C",
                            border: "1px solid #B0D8C0",
                            fontSize: 11,
                            fontWeight: 700,
                            whiteSpace: "normal",
                            maxWidth: "100%",
                          }}
                        >
                          <Zap size={10} aria-hidden="true" style={{ verticalAlign: "-1px", marginRight: 3 }} />
                          {fix.impact}
                        </span>
                      </div>
                      <p style={{ margin: "5px 0 0", fontSize: 12, lineHeight: 1.45, color: "#523632" }}>
                        {fix.description}
                      </p>
                      {showTurnHeatersOn ? (
                        <button
                          type="button"
                          onClick={onApplyBaseline}
                          style={{
                            marginTop: 10,
                            display: "inline-flex",
                            alignItems: "center",
                            gap: 7,
                            padding: "9px 14px",
                            borderRadius: 9,
                            border: "1px solid #B97304",
                            background: "var(--marigold, #E89B1C)",
                            color: "#2B1402",
                            fontSize: 13,
                            fontWeight: 800,
                            cursor: "pointer",
                            whiteSpace: "normal",
                            textAlign: "center",
                            maxWidth: "100%",
                            boxShadow: "0 4px 12px rgba(232, 155, 28, 0.3)",
                            transition: "transform 120ms ease, background 150ms ease",
                          }}
                        >
                          <Flame size={15} aria-hidden="true" />
                          Apply Fix: Turn Heaters On
                        </button>
                      ) : null}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* Fallback CTA if heater_off scenario returned no add_heater fix */}
      {scenario === "heater_off" && !primaryHeaterFixId ? (
        <button
          type="button"
          onClick={onApplyBaseline}
          style={{
            marginTop: 14,
            width: "100%",
            display: "inline-flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 7,
            padding: "10px 14px",
            borderRadius: 10,
            border: "1px solid #B97304",
            background: "var(--marigold, #E89B1C)",
            color: "#2B1402",
            fontSize: 13,
            fontWeight: 800,
            cursor: "pointer",
          }}
        >
          <Flame size={15} aria-hidden="true" />
          Apply Fix: Turn Heaters On
        </button>
      ) : null}
    </section>
  );
}
