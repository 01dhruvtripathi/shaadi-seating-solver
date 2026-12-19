import { useEffect, useId, useRef } from "react";
import { AlertTriangle, HelpCircle, X } from "lucide-react";

export interface ConfirmDialogProps {
  open: boolean;
  lang: "en" | "hi";
  title: string;
  message: string;
  confirmLabel: string;
  cancelLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
  destructive?: boolean;
}

function getFocusable(root: HTMLElement): HTMLElement[] {
  return Array.from(
    root.querySelectorAll<HTMLElement>(
      'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
    )
  ).filter((el) => el.offsetParent !== null || el === document.activeElement);
}

export function ConfirmDialog({
  open,
  lang,
  title,
  message,
  confirmLabel,
  cancelLabel,
  onConfirm,
  onCancel,
  destructive = false,
}: ConfirmDialogProps) {
  const titleId = useId();
  const descId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const cancelBtnRef = useRef<HTMLButtonElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    previousFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const timer = window.setTimeout(() => {
      cancelBtnRef.current?.focus();
    }, 10);
    return () => {
      window.clearTimeout(timer);
      const prev = previousFocusRef.current;
      if (prev && prev.isConnected) prev.focus();
      previousFocusRef.current = null;
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onCancel();
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const focusables = getFocusable(dialogRef.current);
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        const active = document.activeElement;
        if (e.shiftKey) {
          if (active === first || !dialogRef.current.contains(active)) {
            e.preventDefault();
            last.focus();
          }
        } else if (active === last || !dialogRef.current.contains(active)) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onCancel]);

  if (!open) return null;

  const closeLabel = lang === "hi" ? "संवाद बंद करें" : "Close dialog";

  return (
    <div
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onCancel();
      }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1150,
        background: "rgba(38, 10, 17, 0.58)",
        backdropFilter: "blur(3px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
      }}
    >
      <div
        ref={dialogRef}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        lang={lang}
        style={{
          width: "100%",
          maxWidth: 440,
          background: "var(--ivory-card, #FFFDF9)",
          borderRadius: 16,
          border: `1.5px solid ${destructive ? "#D9AFB8" : "var(--marigold-border, #E6C278)"}`,
          boxShadow: "0 24px 56px rgba(38, 10, 17, 0.34)",
          color: "var(--ink, #2C181C)",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            padding: "16px 18px 12px",
            display: "flex",
            alignItems: "flex-start",
            justifyContent: "space-between",
            gap: 12,
            borderBottom: "1px solid var(--border, #E1D1BC)",
            background: destructive ? "var(--maroon-soft, #F7ECEE)" : "var(--marigold-soft, #FDF3DF)",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0 }}>
            <span
              aria-hidden="true"
              style={{
                width: 36,
                height: 36,
                borderRadius: 10,
                flexShrink: 0,
                display: "grid",
                placeItems: "center",
                background: destructive ? "#5C1A2A" : "#B86F00",
                color: "#FFFDF9",
              }}
            >
              {destructive ? <AlertTriangle size={18} /> : <HelpCircle size={18} />}
            </span>
            <h2
              id={titleId}
              style={{
                margin: 0,
                fontFamily: "var(--font-display, Fraunces, Georgia, serif)",
                fontSize: "1.18rem",
                lineHeight: 1.25,
                color: "var(--maroon-deep, #3E0F1B)",
              }}
            >
              {title}
            </h2>
          </div>
          <button
            type="button"
            onClick={onCancel}
            aria-label={closeLabel}
            style={{
              minWidth: 44,
              minHeight: 44,
              margin: "-6px -8px -6px 0",
              borderRadius: 999,
              border: "1px solid transparent",
              background: "transparent",
              color: "var(--maroon-deep, #3E0F1B)",
              display: "grid",
              placeItems: "center",
              cursor: "pointer",
              flexShrink: 0,
            }}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        <div style={{ padding: "16px 18px 14px" }}>
          <p
            id={descId}
            style={{
              margin: 0,
              fontSize: "0.92rem",
              lineHeight: 1.55,
              color: "var(--ink-secondary, #4E353A)",
            }}
          >
            {message}
          </p>
        </div>

        <div
          style={{
            padding: "12px 18px 16px",
            display: "flex",
            alignItems: "center",
            justifyContent: "flex-end",
            gap: 10,
            flexWrap: "wrap",
            borderTop: "1px solid var(--border, #E1D1BC)",
            background: "var(--ivory, #FBF6EE)",
          }}
        >
          <button
            ref={cancelBtnRef}
            type="button"
            className="btn btn-secondary"
            onClick={onCancel}
            style={{ minHeight: 44, padding: "10px 16px" }}
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            className={destructive ? "btn btn-maroon" : "btn btn-primary"}
            onClick={onConfirm}
            style={{
              minHeight: 44,
              padding: "10px 18px",
              background: destructive ? "#7A1628" : undefined,
              borderColor: destructive ? "#4A0D18" : undefined,
              color: destructive ? "#FFFDF9" : undefined,
            }}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
