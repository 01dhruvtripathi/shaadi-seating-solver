import { ChevronLeft, ChevronRight, Pause, Play, X } from "lucide-react";

export interface DemoStoryBarProps {
  active: boolean;
  paused: boolean;
  stepIndex: number;
  totalSteps: number;
  caption: string;
  lang: "en" | "hi";
  onTogglePause: () => void;
  onNext: () => void;
  onPrev: () => void;
  onSkip: () => void;
}

export function DemoStoryBar({
  active,
  paused,
  stepIndex,
  totalSteps,
  caption,
  lang,
  onTogglePause,
  onNext,
  onPrev,
  onSkip,
}: DemoStoryBarProps) {
  if (!active || totalSteps <= 0) return null;

  const isHi = lang === "hi";
  const clampedStep = Math.max(0, Math.min(totalSteps - 1, stepIndex));
  const labels = {
    region: isHi ? "डेमो स्टोरी" : "Demo story narration",
    stepOf: isHi ? `चरण ${clampedStep + 1} / ${totalSteps}` : `Step ${clampedStep + 1} of ${totalSteps}`,
    prev: isHi ? "पिछला" : "Previous",
    next: isHi ? "अगला" : "Next",
    pause: isHi ? "रोकें" : "Pause",
    resume: isHi ? "चलाएं" : "Resume",
    skip: isHi ? "छोड़ें" : "Skip",
  };

  return (
    <div
      role="region"
      aria-label={labels.region}
      lang={lang}
      style={{
        position: "fixed",
        left: 16,
        right: 16,
        bottom: 16,
        zIndex: 960,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          pointerEvents: "auto",
          width: "100%",
          maxWidth: 780,
          background: "linear-gradient(135deg, #3E0F1B 0%, #5C1A2A 100%)",
          color: "#FFFDF9",
          border: "1.5px solid #F5B841",
          borderRadius: 16,
          boxShadow: "0 14px 36px rgba(38, 10, 17, 0.42)",
          padding: "12px 14px",
          display: "flex",
          flexDirection: "column",
          gap: 10,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 10,
            flexWrap: "wrap",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <span
              style={{
                fontSize: "0.75rem",
                fontWeight: 700,
                letterSpacing: "0.05em",
                textTransform: "uppercase",
                color: "#F5B841",
              }}
            >
              {labels.stepOf}
            </span>
            <div aria-hidden="true" style={{ display: "flex", alignItems: "center", gap: 5 }}>
              {Array.from({ length: totalSteps }, (_, idx) => {
                const isCurrent = idx === clampedStep;
                const isDone = idx < clampedStep;
                return (
                  <span
                    key={idx}
                    style={{
                      width: isCurrent ? 20 : 8,
                      height: 8,
                      borderRadius: 999,
                      background: isCurrent
                        ? "#F5B841"
                        : isDone
                          ? "#F7DDA3"
                          : "rgba(255, 253, 249, 0.3)",
                      transition: "width 180ms ease",
                    }}
                  />
                );
              })}
            </div>
          </div>

          <button
            type="button"
            onClick={onSkip}
            style={{
              minHeight: 44,
              padding: "0 12px",
              borderRadius: 10,
              border: "1px solid rgba(255, 253, 249, 0.32)",
              background: "rgba(255, 253, 249, 0.1)",
              color: "#FFFDF9",
              fontSize: "0.82rem",
              fontWeight: 600,
              display: "inline-flex",
              alignItems: "center",
              gap: 6,
              cursor: "pointer",
            }}
          >
            <X size={15} aria-hidden="true" />
            {labels.skip}
          </button>
        </div>

        <p
          aria-live="polite"
          style={{
            margin: 0,
            fontSize: "0.95rem",
            lineHeight: 1.45,
            fontWeight: 500,
            color: "#FFF9F0",
          }}
        >
          {caption}
        </p>

        <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            onClick={onPrev}
            disabled={clampedStep === 0}
            style={{
              minHeight: 44,
              minWidth: 44,
              padding: "0 12px",
              borderRadius: 10,
              border: "1px solid rgba(255, 253, 249, 0.32)",
              background: "rgba(255, 253, 249, 0.12)",
              color: "#FFFDF9",
              fontSize: "0.82rem",
              fontWeight: 600,
              display: "inline-flex",
              alignItems: "center",
              gap: 5,
              cursor: clampedStep === 0 ? "not-allowed" : "pointer",
              opacity: clampedStep === 0 ? 0.5 : 1,
            }}
          >
            <ChevronLeft size={16} aria-hidden="true" />
            {labels.prev}
          </button>

          <button
            type="button"
            onClick={onTogglePause}
            aria-pressed={paused}
            style={{
              minHeight: 44,
              padding: "0 14px",
              borderRadius: 10,
              border: "1px solid #C87F0B",
              background: "#F5B841",
              color: "#3E0F1B",
              fontSize: "0.84rem",
              fontWeight: 700,
              display: "inline-flex",
              alignItems: "center",
              gap: 6,
              cursor: "pointer",
            }}
          >
            {paused ? <Play size={16} aria-hidden="true" /> : <Pause size={16} aria-hidden="true" />}
            {paused ? labels.resume : labels.pause}
          </button>

          <button
            type="button"
            onClick={onNext}
            style={{
              minHeight: 44,
              padding: "0 14px",
              borderRadius: 10,
              border: "1px solid rgba(245, 184, 65, 0.65)",
              background: "rgba(245, 184, 65, 0.2)",
              color: "#FFFDF9",
              fontSize: "0.84rem",
              fontWeight: 700,
              display: "inline-flex",
              alignItems: "center",
              gap: 5,
              cursor: "pointer",
            }}
          >
            {labels.next}
            <ChevronRight size={16} aria-hidden="true" />
          </button>
        </div>
      </div>
    </div>
  );
}
