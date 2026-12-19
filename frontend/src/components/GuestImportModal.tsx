import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { DragEvent } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  FlaskConical,
  Upload,
  X,
} from "lucide-react";
import type { Guest } from "../types";
import { CSV_TEMPLATE, SAMPLE_BAD_CSV, parseGuestsCsv } from "../utils/csvImport";

export interface GuestImportModalProps {
  open: boolean;
  lang: "en" | "hi";
  existingGuests: Guest[];
  onClose: () => void;
  onImport: (guests: Guest[], mode: "append" | "replace") => void;
}

function downloadTemplate() {
  const blob = new Blob([CSV_TEMPLATE], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "shaadi-guests-template.csv";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export function GuestImportModal({
  open,
  lang,
  existingGuests,
  onClose,
  onImport,
}: GuestImportModalProps) {
  const isHi = lang === "hi";
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [csvText, setCsvText] = useState("");
  const [fileName, setFileName] = useState("");
  const [dragging, setDragging] = useState(false);
  const [mode, setMode] = useState<"append" | "replace">("replace");

  const prevOpenRef = useRef(false);

  useEffect(() => {
    const justOpened = open && !prevOpenRef.current;
    prevOpenRef.current = open;
    if (!justOpened) return;
    setCsvText("");
    setFileName("");
    setDragging(false);
    setMode(existingGuests.length > 0 ? "append" : "replace");
  }, [open, existingGuests.length]);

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
  }, [open, onClose]);

  const parsed = useMemo(() => {
    if (!csvText.trim()) return null;
    return parseGuestsCsv(csvText, mode === "append" ? existingGuests : [], lang);
  }, [csvText, mode, existingGuests, lang]);

  if (!open) return null;

  const readFile = (file: File) => {
    setFileName(file.name);
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") setCsvText(reader.result);
    };
    reader.readAsText(file);
  };

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) readFile(file);
  };

  const validCount = parsed?.guests.length ?? 0;
  const skippedCount = parsed?.skippedRows ?? 0;

  return (
    <div
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1080,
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
        data-modal-layer="sub"
        lang={lang}
        style={{
          width: "100%",
          maxWidth: 740,
          maxHeight: "min(90vh, 820px)",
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
            <h2
              id={titleId}
              style={{
                margin: 0,
                fontFamily: "var(--font-display, Fraunces, Georgia, serif)",
                fontSize: "1.28rem",
                color: "#FFFDF9",
                display: "flex",
                alignItems: "center",
                gap: 8,
              }}
            >
              <FileSpreadsheet size={20} aria-hidden="true" />
              {isHi ? "CSV से मेहमान इम्पोर्ट करें" : "Import Guests from CSV"}
            </h2>
            <p style={{ margin: "3px 0 0", fontSize: "0.82rem", color: "#F6E7D0" }}>
              {isHi
                ? "कॉलम अपने-आप पहचान लिए जाते हैं। गलत पंक्तियाँ साफ़ सुझाव के साथ छोड़ दी जाती हैं।"
                : "Columns are detected automatically. Bad rows are skipped and explained clearly."}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={isHi ? "CSV इम्पोर्ट बंद करें" : "Close CSV import"}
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
            }}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        {/* Body */}
        <div style={{ flex: 1, overflowY: "auto", padding: "16px 20px", display: "flex", flexDirection: "column", gap: 14 }}>
          {/* Helper actions */}
          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={downloadTemplate}
              style={{ minHeight: 44, padding: "0 13px" }}
            >
              <Download size={16} aria-hidden="true" />
              {isHi ? "टेम्पलेट डाउनलोड करें" : "Download CSV template"}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                setFileName("sample-with-3-bad-rows.csv");
                setCsvText(SAMPLE_BAD_CSV);
              }}
              style={{ minHeight: 44, padding: "0 13px" }}
            >
              <FlaskConical size={16} aria-hidden="true" />
              {isHi ? "3 गलत पंक्तियों वाला नमूना आज़माएं" : "Try CSV with 3 bad rows"}
            </button>
          </div>

          {/* Dropzone */}
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            style={{
              padding: "18px 16px",
              borderRadius: 14,
              border: `2px dashed ${dragging ? "#5C1A2A" : "#C9B292"}`,
              background: dragging ? "#F7ECEE" : "var(--ivory, #FBF6EE)",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 8,
              textAlign: "center",
            }}
          >
            <Upload size={22} aria-hidden="true" style={{ color: "#5C1A2A" }} />
            <div style={{ fontWeight: 700, fontSize: "0.9rem", color: "#3E0F1B" }}>
              {fileName
                ? fileName
                : isHi
                  ? "CSV फ़ाइल यहाँ छोड़ें या चुनें"
                  : "Drag and drop a CSV file here"}
            </div>
            <div style={{ fontSize: "0.78rem", color: "#5F474B" }}>
              name, age, family, side, diet, wheelchair, needs, keep_apart
            </div>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,text/csv"
              aria-label={isHi ? "CSV फ़ाइल चुनें" : "Choose CSV file"}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) readFile(file);
              }}
              style={{ display: "none" }}
            />
            <button
              type="button"
              className="btn btn-maroon"
              onClick={() => fileInputRef.current?.click()}
              style={{ minHeight: 44, padding: "0 16px", marginTop: 2 }}
            >
              {isHi ? "फ़ाइल चुनें" : "Browse CSV file"}
            </button>
          </div>

          {/* Import mode toggle */}
          {existingGuests.length > 0 && (
            <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap", fontSize: "0.85rem" }}>
              <span style={{ fontWeight: 700, color: "#3E0F1B" }}>
                {isHi ? "मौजूदा सूची के साथ:" : "With existing guests:"}
              </span>
              <button
                type="button"
                aria-pressed={mode === "append"}
                onClick={() => setMode("append")}
                className={mode === "append" ? "btn btn-maroon" : "btn btn-secondary"}
                style={{ minHeight: 44, padding: "0 12px" }}
              >
                {isHi ? "जोड़ें (Append)" : "Add to list"}
              </button>
              <button
                type="button"
                aria-pressed={mode === "replace"}
                onClick={() => setMode("replace")}
                className={mode === "replace" ? "btn btn-maroon" : "btn btn-secondary"}
                style={{ minHeight: 44, padding: "0 12px" }}
              >
                {isHi ? "बदलें (Replace)" : "Replace list"}
              </button>
            </div>
          )}

          {parsed && (
            <>
              {/* Auto-detected column pills */}
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <div style={{ fontSize: "0.78rem", fontWeight: 700, color: "#3E0F1B" }}>
                  {isHi ? "पहचाने गए कॉलम:" : "Auto-detected columns:"}
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                  {parsed.detectedColumns.map((col) => (
                    <span
                      key={`${col.field}-${col.index}`}
                      style={{
                        padding: "4px 10px",
                        borderRadius: 999,
                        background: "#E7F2ED",
                        border: "1px solid #5E9E84",
                        color: "#133C2C",
                        fontSize: "0.76rem",
                        fontWeight: 700,
                      }}
                    >
                      {col.header} → {col.field}
                    </span>
                  ))}
                  {parsed.missingHeaders.map((field) => (
                    <span
                      key={field}
                      style={{
                        padding: "4px 10px",
                        borderRadius: 999,
                        background: "#FCECE6",
                        border: "1px solid #C84B28",
                        color: "#5A1D0D",
                        fontSize: "0.76rem",
                        fontWeight: 700,
                      }}
                    >
                      {isHi ? `गायब: ${field}` : `Missing: ${field}`}
                    </span>
                  ))}
                </div>
              </div>

              {/* Row errors */}
              {parsed.errors.length > 0 && (
                <div
                  role="alert"
                  style={{
                    padding: "12px 14px",
                    borderRadius: 12,
                    background: "#F7ECEE",
                    border: "1.5px solid #B0425B",
                    color: "#3E0F1B",
                    display: "flex",
                    flexDirection: "column",
                    gap: 8,
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: 7, fontWeight: 700, fontSize: "0.88rem" }}>
                    <AlertTriangle size={17} aria-hidden="true" />
                    {isHi
                      ? `${skippedCount} गलत पंक्तियाँ छोड़ी गईं (नीचे ठीक करने का सुझाव देखें):`
                      : `${skippedCount} row${skippedCount === 1 ? "" : "s"} skipped — fix hints below:`}
                  </div>
                  <ul style={{ margin: 0, paddingLeft: 18, display: "flex", flexDirection: "column", gap: 5, fontSize: "0.82rem" }}>
                    {parsed.errors.map((err, idx) => (
                      <li key={`${err.row}-${err.field}-${idx}`}>
                        <strong>{err.message}</strong>{" "}
                        <span style={{ color: "#5F474B" }}>— {err.fixHint}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Warnings */}
              {parsed.warnings.length > 0 && (
                <div
                  role="status"
                  style={{
                    padding: "10px 12px",
                    borderRadius: 10,
                    background: "#FDF3DF",
                    border: "1px solid #C9922B",
                    color: "#4A2B00",
                    fontSize: "0.82rem",
                  }}
                >
                  {parsed.warnings.map((w, idx) => (
                    <div key={`${w.row}-${w.field}-${idx}`}>
                      <strong>{w.message}</strong> — {w.fixHint}
                    </div>
                  ))}
                </div>
              )}

              {/* Valid rows preview table */}
              {validCount > 0 && (
                <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: "0.84rem", fontWeight: 700, color: "#133C2C" }}>
                    <CheckCircle2 size={16} aria-hidden="true" />
                    {isHi
                      ? `सही पंक्तियाँ (${validCount})`
                      : `Valid rows preview (${validCount} ready)`}
                  </div>
                  <div style={{ overflowX: "auto", border: "1px solid var(--border, #E1D1BC)", borderRadius: 10 }}>
                    <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.8rem" }}>
                      <thead>
                        <tr style={{ background: "var(--ivory-warm, #F4EBDC)", textAlign: "left" }}>
                          <th style={{ padding: "7px 9px" }}>{isHi ? "नाम" : "Name"}</th>
                          <th style={{ padding: "7px 9px" }}>{isHi ? "उम्र" : "Age"}</th>
                          <th style={{ padding: "7px 9px" }}>{isHi ? "परिवार" : "Family"}</th>
                          <th style={{ padding: "7px 9px" }}>{isHi ? "पक्ष" : "Side"}</th>
                          <th style={{ padding: "7px 9px" }}>{isHi ? "भोजन" : "Diet"}</th>
                          <th style={{ padding: "7px 9px" }}>{isHi ? "विशेष" : "Needs"}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {parsed.guests.slice(0, 12).map((g) => (
                          <tr key={g.id} style={{ borderTop: "1px solid var(--border, #E1D1BC)" }}>
                            <td style={{ padding: "6px 9px", fontWeight: 600 }}>{g.name}</td>
                            <td style={{ padding: "6px 9px" }}>{g.age}</td>
                            <td style={{ padding: "6px 9px" }}>{g.family_id}</td>
                            <td style={{ padding: "6px 9px" }}>{g.side}</td>
                            <td style={{ padding: "6px 9px" }}>{g.diet}</td>
                            <td style={{ padding: "6px 9px" }}>
                              {[
                                g.is_elder ? "Elder" : "",
                                g.wheelchair ? "Wheelchair" : "",
                                g.is_minor ? "Child" : "",
                                g.feud_ids?.length ? `Apart(${g.feud_ids.length})` : "",
                              ]
                                .filter(Boolean)
                                .join(" · ") || "—"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {validCount > 12 && (
                    <div style={{ fontSize: "0.76rem", color: "#5F474B" }}>
                      {isHi
                        ? `+ ${validCount - 12} और सही मेहमान इम्पोर्ट होंगे।`
                        : `+ ${validCount - 12} more valid guests will be imported.`}
                    </div>
                  )}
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
            onClick={onClose}
            style={{ minHeight: 44, padding: "0 14px" }}
          >
            {isHi ? "रद्द करें" : "Cancel"}
          </button>

          <button
            type="button"
            className="btn btn-primary"
            disabled={validCount === 0}
            onClick={() => {
              if (!parsed || parsed.guests.length === 0) return;
              onImport(parsed.guests, mode);
              onClose();
            }}
            style={{ minHeight: 44, padding: "0 18px" }}
          >
            <CheckCircle2 size={17} aria-hidden="true" />
            {isHi
              ? `${validCount} सही पंक्तियाँ इम्पोर्ट करें${skippedCount > 0 ? ` (${skippedCount} छोड़ी गईं)` : ""}`
              : `Import ${validCount} valid row${validCount === 1 ? "" : "s"}${skippedCount > 0 ? ` (${skippedCount} skipped)` : ""}`}
          </button>
        </div>
      </div>
    </div>
  );
}
