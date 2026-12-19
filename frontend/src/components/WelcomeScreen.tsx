import { useEffect, useId, useRef } from "react";
import { Accessibility, Flame, Loader2, Sparkles, UserPlus, Users, X } from "lucide-react";

export interface WelcomeScreenProps {
  lang: "en" | "hi";
  open: boolean;
  onTryDemo: () => void;
  onStartCustom: () => void;
  onDismiss?: () => void;
  busy?: boolean;
}

const COPY = {
  en: {
    eyebrow: "Winter Wedding Banquet Planner",
    title: "Shaadi Seating Solver",
    lead: "Seat every family warmly, safely, and without table drama — in seconds.",
    chipGuests: "400 guests seated in ~1s",
    chipElders: "Warm spots for elders",
    chipAccess: "Wheelchairs & uncles apart",
    chipLate: "Late RSVPs without chaos",
    tryDemo: "Try the demo wedding",
    tryDemoHint: "1-click load & solve",
    startCustom: "Start with my guests",
    startCustomHint: "3-step guided setup",
    busyLabel: "Preparing your seating plan...",
    poweredBy: "Powered by AWS",
    dismiss: "Skip welcome screen",
  },
  hi: {
    eyebrow: "सर्दियों की शादी के लिए बैठने की योजना",
    title: "शादी सीटिंग सॉल्वर",
    lead: "हर परिवार को गरमाहट, सुविधा और बिना झगड़े के सेकंडों में बिठाएं।",
    chipGuests: "400 मेहमान ~1 सेकंड में",
    chipElders: "बुजुर्गों के लिए गर्म सीटें",
    chipAccess: "व्हीलचेयर व नाराज़ रिश्तेदार अलग",
    chipLate: "देर से आने वाले मेहमान आसानी से",
    tryDemo: "डेमो शादी आज़माएं",
    tryDemoHint: "1-क्लिक में लोड और प्लान",
    startCustom: "मेरे मेहमानों से शुरू करें",
    startCustomHint: "3 आसान चरण",
    busyLabel: "आपकी सीटिंग योजना तैयार हो रही है...",
    poweredBy: "AWS द्वारा संचालित",
    dismiss: "स्वागत स्क्रीन बंद करें",
  },
} as const;

export function WelcomeScreen({
  lang,
  open,
  onTryDemo,
  onStartCustom,
  onDismiss,
  busy = false,
}: WelcomeScreenProps) {
  const titleId = useId();
  const descId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const demoBtnRef = useRef<HTMLButtonElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);
  const t = COPY[lang];

  useEffect(() => {
    if (!open) return;
    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const timer = window.setTimeout(() => demoBtnRef.current?.focus(), 15);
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
      if (e.key === "Escape" && onDismiss && !busy) {
        e.preventDefault();
        onDismiss();
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const items = Array.from(
          dialogRef.current.querySelectorAll<HTMLElement>(
            'button:not([disabled]), [href], [tabindex]:not([tabindex="-1"])'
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
  }, [open, onDismiss, busy]);

  if (!open) return null;

  return (
    <div
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget && onDismiss && !busy) onDismiss();
      }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1100,
        background: "rgba(38, 10, 17, 0.62)",
        backdropFilter: "blur(4px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
        overflowY: "auto",
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        lang={lang}
        style={{
          width: "100%",
          maxWidth: 620,
          background: "var(--ivory-card, #FFFDF9)",
          borderRadius: 20,
          border: "1.5px solid var(--marigold-border, #E6C278)",
          boxShadow: "0 28px 68px rgba(38, 10, 17, 0.4)",
          overflow: "hidden",
          color: "var(--ink, #2C181C)",
        }}
      >
        <div
          style={{
            position: "relative",
            padding: "24px 24px 22px",
            background:
              "radial-gradient(circle at 15% 15%, rgba(245, 184, 65, 0.24), transparent 42%), radial-gradient(circle at 88% 12%, rgba(200, 75, 40, 0.24), transparent 44%), linear-gradient(135deg, #3E0F1B 0%, #5C1A2A 68%, #6D2032 100%)",
            color: "#FFFDF9",
            borderBottom: "4px solid #E89B1C",
          }}
        >
          {onDismiss && (
            <button
              type="button"
              onClick={onDismiss}
              disabled={busy}
              aria-label={t.dismiss}
              style={{
                position: "absolute",
                top: 12,
                right: 12,
                minWidth: 44,
                minHeight: 44,
                borderRadius: 999,
                border: "1px solid rgba(255, 253, 249, 0.34)",
                background: "rgba(255, 253, 249, 0.12)",
                color: "#FFFDF9",
                display: "grid",
                placeItems: "center",
                cursor: busy ? "not-allowed" : "pointer",
              }}
            >
              <X size={18} aria-hidden="true" />
            </button>
          )}

          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 6,
              padding: "4px 10px",
              borderRadius: 999,
              background: "rgba(245, 184, 65, 0.18)",
              border: "1px solid rgba(245, 184, 65, 0.52)",
              color: "#FFE29A",
              fontSize: "0.74rem",
              fontWeight: 700,
              letterSpacing: "0.05em",
              textTransform: "uppercase",
              marginBottom: 12,
            }}
          >
            <Sparkles size={13} aria-hidden="true" />
            {t.eyebrow}
          </div>

          <h1
            id={titleId}
            style={{
              margin: 0,
              fontFamily: "var(--font-display, Fraunces, Georgia, serif)",
              fontSize: "clamp(1.7rem, 4.5vw, 2.35rem)",
              lineHeight: 1.12,
              fontWeight: 700,
              color: "#FFFDF9",
              paddingRight: onDismiss ? 44 : 0,
            }}
          >
            {t.title}
          </h1>
          <p
            id={descId}
            style={{
              margin: "10px 0 0",
              fontSize: "0.98rem",
              lineHeight: 1.5,
              color: "#F9EEDB",
              maxWidth: "46ch",
            }}
          >
            {t.lead}
          </p>
        </div>

        <div style={{ padding: "20px 24px 18px", display: "flex", flexDirection: "column", gap: 18 }}>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
              gap: 10,
            }}
          >
            {[
              { icon: Users, text: t.chipGuests, tint: "#F7ECEE", ink: "#5C1A2A" },
              { icon: Flame, text: t.chipElders, tint: "#FCECE6", ink: "#7D2710" },
              { icon: Accessibility, text: t.chipAccess, tint: "#E7F2ED", ink: "#133C2C" },
              { icon: UserPlus, text: t.chipLate, tint: "#FDF3DF", ink: "#5A3600" },
            ].map(({ icon: Icon, text, tint, ink }) => (
              <div
                key={text}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 9,
                  padding: "10px 12px",
                  borderRadius: 12,
                  background: tint,
                  border: "1px solid rgba(92, 26, 42, 0.12)",
                  color: ink,
                  fontSize: "0.86rem",
                  fontWeight: 600,
                }}
              >
                <Icon size={17} aria-hidden="true" style={{ flexShrink: 0 }} />
                <span>{text}</span>
              </div>
            ))}
          </div>

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
              gap: 12,
            }}
          >
            <button
              ref={demoBtnRef}
              type="button"
              onClick={onTryDemo}
              disabled={busy}
              className="btn btn-primary"
              style={{
                minHeight: 58,
                padding: "12px 18px",
                borderRadius: 14,
                flexDirection: "column",
                gap: 2,
                whiteSpace: "normal",
                textAlign: "center",
              }}
            >
              <span style={{ display: "inline-flex", alignItems: "center", gap: 8, fontSize: "0.98rem" }}>
                {busy ? (
                  <Loader2 size={18} className="spinner" aria-hidden="true" />
                ) : (
                  <Sparkles size={18} aria-hidden="true" />
                )}
                {busy ? t.busyLabel : t.tryDemo}
              </span>
              {!busy && (
                <span style={{ fontSize: "0.75rem", fontWeight: 600, opacity: 0.9 }}>
                  {t.tryDemoHint}
                </span>
              )}
            </button>

            <button
              type="button"
              onClick={onStartCustom}
              disabled={busy}
              className="btn btn-secondary"
              style={{
                minHeight: 58,
                padding: "12px 18px",
                borderRadius: 14,
                flexDirection: "column",
                gap: 2,
                whiteSpace: "normal",
                textAlign: "center",
                borderWidth: 1.5,
                borderColor: "var(--maroon-border, #D9AFB8)",
                color: "var(--maroon-deep, #3E0F1B)",
              }}
            >
              <span style={{ display: "inline-flex", alignItems: "center", gap: 8, fontSize: "0.96rem", fontWeight: 700 }}>
                <Users size={18} aria-hidden="true" />
                {t.startCustom}
              </span>
              <span style={{ fontSize: "0.75rem", fontWeight: 500, color: "var(--ink-muted, #5F474B)" }}>
                {t.startCustomHint}
              </span>
            </button>
          </div>
        </div>

        <div
          style={{
            padding: "11px 24px 14px",
            borderTop: "1px solid var(--border, #E1D1BC)",
            background: "var(--ivory, #FBF6EE)",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 8,
            flexWrap: "wrap",
            fontSize: "0.76rem",
            color: "var(--ink-muted, #5F474B)",
          }}
        >
          <span style={{ fontWeight: 600 }}>{t.poweredBy}</span>
          <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
            {["Amplify", "Step Functions", "Lambda"].map((badge) => (
              <span
                key={badge}
                style={{
                  padding: "3px 9px",
                  borderRadius: 999,
                  background: "#FFFDF9",
                  border: "1px solid var(--border-strong, #C9B292)",
                  color: "var(--maroon-deep, #3E0F1B)",
                  fontWeight: 700,
                  fontSize: "0.72rem",
                }}
              >
                {badge}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
