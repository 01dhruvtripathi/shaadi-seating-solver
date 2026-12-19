import { useEffect } from "react";
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from "lucide-react";

export type ToastKind = "success" | "info" | "warning" | "error";

export interface ToastItem {
  id: string;
  message: string;
  kind: ToastKind;
  durationMs?: number;
}

export interface ToastHostProps {
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
}

const STYLE_MAP: Record<
  ToastKind,
  { bg: string; border: string; ink: string; badge: string; label: string }
> = {
  success: {
    bg: "#E7F2ED",
    border: "#5E9E84",
    ink: "#133C2C",
    badge: "#1E523F",
    label: "Done",
  },
  info: {
    bg: "#FDF3DF",
    border: "#C9922B",
    ink: "#4A2B00",
    badge: "#8F5700",
    label: "Note",
  },
  warning: {
    bg: "#FCECE6",
    border: "#C84B28",
    ink: "#5A1D0D",
    badge: "#A43A1C",
    label: "Check",
  },
  error: {
    bg: "#F7ECEE",
    border: "#8E2840",
    ink: "#3E0F1B",
    badge: "#6E1A2E",
    label: "Problem",
  },
};

function ToastIcon({ kind }: { kind: ToastKind }) {
  if (kind === "success") return <CheckCircle2 size={17} aria-hidden="true" />;
  if (kind === "warning") return <AlertTriangle size={17} aria-hidden="true" />;
  if (kind === "error") return <XCircle size={17} aria-hidden="true" />;
  return <Info size={17} aria-hidden="true" />;
}

function ToastEntry({ toast, onDismiss }: { toast: ToastItem; onDismiss: (id: string) => void }) {
  const duration = toast.durationMs ?? (toast.kind === "error" ? 7000 : 4500);
  const style = STYLE_MAP[toast.kind];

  useEffect(() => {
    if (duration <= 0) return;
    const timer = window.setTimeout(() => onDismiss(toast.id), duration);
    return () => window.clearTimeout(timer);
  }, [toast.id, duration, onDismiss]);

  return (
    <div
      role={toast.kind === "error" || toast.kind === "warning" ? "alert" : "status"}
      style={{
        pointerEvents: "auto",
        display: "flex",
        alignItems: "center",
        gap: 10,
        padding: "8px 8px 8px 12px",
        borderRadius: 12,
        background: style.bg,
        border: `1.5px solid ${style.border}`,
        color: style.ink,
        boxShadow: "0 10px 26px rgba(38, 10, 17, 0.18)",
        maxWidth: "min(380px, calc(100vw - 24px))",
      }}
    >
      <span style={{ color: style.badge, flexShrink: 0, display: "grid", placeItems: "center" }}>
        <ToastIcon kind={toast.kind} />
      </span>
      <div style={{ flex: 1, minWidth: 0, fontSize: "0.85rem", lineHeight: 1.4 }}>
        <strong style={{ marginRight: 6 }}>{style.label}:</strong>
        <span>{toast.message}</span>
      </div>
      <button
        type="button"
        onClick={() => onDismiss(toast.id)}
        aria-label={`Dismiss notification: ${toast.message}`}
        style={{
          minWidth: 44,
          minHeight: 44,
          borderRadius: 10,
          border: "1px solid transparent",
          background: "transparent",
          color: style.ink,
          display: "grid",
          placeItems: "center",
          cursor: "pointer",
          flexShrink: 0,
        }}
      >
        <X size={16} aria-hidden="true" />
      </button>
    </div>
  );
}

export function ToastHost({ toasts, onDismiss }: ToastHostProps) {
  if (toasts.length === 0) return null;
  return (
    <div
      aria-live="polite"
      aria-relevant="additions"
      style={{
        position: "fixed",
        bottom: 18,
        right: 18,
        zIndex: 60,
        display: "flex",
        flexDirection: "column-reverse",
        alignItems: "flex-end",
        gap: 8,
        pointerEvents: "none",
      }}
    >
      {toasts.map((toast) => (
        <ToastEntry key={toast.id} toast={toast} onDismiss={onDismiss} />
      ))}
    </div>
  );
}
