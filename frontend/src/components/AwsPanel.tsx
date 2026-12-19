import { useMemo } from "react";
import { Cloud, ExternalLink, X } from "lucide-react";
import type { AwsMeta, TimingsMeta } from "../types";
import { estimateSolveCost } from "../utils/costEstimate";

export type AwsMetaLike = AwsMeta & {
  api_memory_mb?: number | null;
  state_machine_arn_hint?: string | null;
};

export interface AwsPanelProps {
  lang: "en" | "hi";
  timings: TimingsMeta | null;
  awsMeta: AwsMetaLike | null;
  executionArn?: string | null;
  lastElapsedSec: number | null;
  healthLatencyMs: number | null;
  isOfflineSample: boolean;
  onClose?: () => void;
}

export function AwsPanel({
  lang,
  timings,
  awsMeta,
  executionArn,
  lastElapsedSec,
  healthLatencyMs,
  isOfflineSample,
  onClose,
}: AwsPanelProps) {
  const isHi = lang === "hi";
  const cost = useMemo(
    () =>
      estimateSolveCost({
        solveSeeds: awsMeta?.seeds ?? 5,
        solveMemoryMb: awsMeta?.solve_memory_mb ?? 1769,
        apiMemoryMb: awsMeta?.api_memory_mb ?? 512,
        solveDurationSec:
          lastElapsedSec ??
          (typeof timings?.solve_max_ms === "number"
            ? timings.solve_max_ms / 1000
            : typeof timings?.solve_ms === "number"
              ? timings.solve_ms / 1000
              : 1.8),
      }),
    [
      awsMeta?.seeds,
      awsMeta?.solve_memory_mb,
      awsMeta?.api_memory_mb,
      lastElapsedSec,
      timings?.solve_max_ms,
      timings?.solve_ms,
    ],
  );

  const stageRows = useMemo(() => {
    const items: Array<{ label: string; ms: number }> = [];
    if (timings) {
      if (typeof timings.validate_ms === "number") items.push({ label: "Validate", ms: timings.validate_ms });
      if (typeof timings.solve_max_ms === "number") {
        items.push({ label: "Solve max (×5 Map)", ms: timings.solve_max_ms });
      } else if (typeof timings.solve_ms === "number") {
        items.push({ label: "Solve (×5 seeds)", ms: timings.solve_ms });
      }
      if (typeof timings.pick_best_ms === "number") {
        items.push({ label: "PickBest", ms: timings.pick_best_ms });
      } else if (typeof timings.pick_ms === "number") {
        items.push({ label: "PickBest", ms: timings.pick_ms });
      }
      if (typeof timings.explain_ms === "number") items.push({ label: "Explain", ms: timings.explain_ms });
      if (typeof timings.save_ms === "number") {
        items.push({ label: "DynamoDB Save", ms: timings.save_ms });
      } else if (typeof timings.persist_ms === "number") {
        items.push({ label: "DynamoDB Save", ms: timings.persist_ms });
      }
      if (typeof timings.baseline_comfort_ms === "number") {
        items.push({ label: "Sample comfort", ms: timings.baseline_comfort_ms });
      }
      if (typeof timings.baseline_family_ms === "number") {
        items.push({ label: "Sample family", ms: timings.baseline_family_ms });
      }
      if (typeof timings.baseline_fewest_changes_ms === "number") {
        items.push({ label: "Sample fewest moves", ms: timings.baseline_fewest_changes_ms });
      }
      if (typeof timings.repair_ms === "number") {
        items.push({ label: "Sample late RSVP repair", ms: timings.repair_ms });
      }
      if (typeof timings.conflict_explain_ms === "number") {
        items.push({ label: "Sample conflict check", ms: timings.conflict_explain_ms });
      }
      if (items.length === 0 && typeof timings.total_ms === "number") {
        items.push({ label: "Total workflow", ms: timings.total_ms });
      }
    }
    if (items.length === 0 && lastElapsedSec !== null) {
      items.push({ label: isOfflineSample ? "Recorded sample solve" : "End-to-end solve", ms: Math.round(lastElapsedSec * 1000) });
    }
    if (items.length === 0 && healthLatencyMs !== null) {
      items.push({ label: "GET /health round-trip", ms: healthLatencyMs });
    }
    const maxMs = Math.max(1, ...items.map((i) => i.ms));
    return items.map((i) => ({ ...i, pct: Math.max(4, Math.min(100, (i.ms / maxMs) * 100)) }));
  }, [timings, lastElapsedSec, healthLatencyMs, isOfflineSample]);

  const effectiveArn = executionArn || awsMeta?.execution_arn || null;
  const smHint = awsMeta?.state_machine_arn_hint || awsMeta?.state_machine_arn || null;
  const activeRun = Boolean(effectiveArn || lastElapsedSec !== null);
  const nodes = [
    { id: "amplify", label: "Amplify", sub: "React + Vite", lit: true },
    { id: "apigw", label: "API Gateway", sub: "HTTP · 10/20", lit: !isOfflineSample },
    { id: "lambda", label: "API Lambda", sub: "Validate/Route", lit: !isOfflineSample && (activeRun || healthLatencyMs !== null) },
    { id: "sfn", label: "Step Functions", sub: "Express ×5 Map", lit: activeRun && !isOfflineSample },
    { id: "ddb", label: "DynamoDB", sub: "On-demand", lit: activeRun && !isOfflineSample },
  ];

  const consoleHref =
    awsMeta?.console_url ||
    (effectiveArn && effectiveArn.startsWith("arn:aws:states:")
      ? `https://${effectiveArn.split(":")[3] || "ap-south-1"}.console.aws.amazon.com/states/home?region=${effectiveArn.split(":")[3] || "ap-south-1"}#/v2/executions/details/${encodeURIComponent(effectiveArn)}`
      : null);

  return (
    <section
      className="surface-card win-panel fade-in"
      aria-label={isHi ? "यह AWS पर कैसे चलता है" : "How this runs on AWS"}
    >
      <div className="win-panel-head">
        <div>
          <span className="win-eyebrow">
            <Cloud size={12} aria-hidden="true" /> AWS ap-south-1 (Mumbai)
          </span>
          <h2 className="win-panel-title">
            {isHi ? "यह AWS पर कैसे चलता है" : "How this runs on AWS"}
          </h2>
          <p className="win-panel-sub">
            {isOfflineSample
              ? isHi
                ? "ऑफ़लाइन सैंपल मोड — लाइव AWS अनुरोध नहीं।"
                : "Viewing offline sample data; live pipeline highlights light up when connected to API Gateway."
              : isHi
                ? "अंतिम अनुरोध में सक्रिय हुई AWS सेवाएँ प्रकाशित हैं।"
                : "Lights up Amplify → API Gateway → Lambda → Step Functions → DynamoDB for your last request."}
          </p>
        </div>
        {onClose && (
          <button
            type="button"
            className="btn btn-ghost"
            aria-label={isHi ? "AWS पैनल बंद करें" : "Close AWS architecture panel"}
            onClick={onClose}
          >
            <X size={15} aria-hidden="true" />
          </button>
        )}
      </div>

      {/* Inline SVG architecture flow */}
      <div className="aws-svg-wrap">
        <svg
          viewBox="0 0 760 112"
          className="aws-flow-svg"
          role="img"
          aria-label="AWS serverless pipeline: Amplify to API Gateway to Lambda to Step Functions to DynamoDB"
        >
          {nodes.map((node, i) => {
            const x = 10 + i * 150;
            const y = 18;
            const w = 128;
            const h = 72;
            const lit = node.lit;
            return (
              <g key={node.id} className={lit ? "aws-node is-lit" : "aws-node"}>
                <rect
                  x={x}
                  y={y}
                  width={w}
                  height={h}
                  rx="12"
                  fill={lit ? "#FDF3DF" : "#F4EBDC"}
                  stroke={lit ? "#5C1A2A" : "#C9B292"}
                  strokeWidth={lit ? "2" : "1.2"}
                />
                <circle cx={x + 16} cy={y + 18} r="4.5" fill={lit ? "#1E523F" : "#9E8B76"} />
                <text x={x + 28} y={y + 22} fontSize="11.5" fontWeight="700" fill="#2C181C">
                  {node.label}
                </text>
                <text x={x + 14} y={y + 44} fontSize="10.5" fill="#4E353A">
                  {node.sub}
                </text>
                <text x={x + 14} y={y + 60} fontSize="9.5" fontWeight="600" fill={lit ? "#1E523F" : "#5F474B"}>
                  {lit ? (activeRun ? "Active" : "Ready") : isOfflineSample ? "Offline" : "Idle"}
                </text>
                {i < nodes.length - 1 && (
                  <g>
                    <line
                      x1={x + w}
                      y1={y + h / 2}
                      x2={x + 150}
                      y2={y + h / 2}
                      stroke={lit && nodes[i + 1].lit ? "#C84B28" : "#C9B292"}
                      strokeWidth={lit && nodes[i + 1].lit ? "2.4" : "1.5"}
                    />
                    <polygon
                      points={`${x + 150},${y + h / 2} ${x + 142},${y + h / 2 - 4} ${x + 142},${y + h / 2 + 4}`}
                      fill={lit && nodes[i + 1].lit ? "#C84B28" : "#C9B292"}
                    />
                  </g>
                )}
              </g>
            );
          })}
        </svg>
      </div>

      <div className="aws-detail-grid">
        <div className="aws-subcard">
          <h3 className="aws-subcard-title">
            {isHi ? "अंतिम चरण समय" : "Measured stage timings"}
          </h3>
          {stageRows.length === 0 ? (
            <p className="aws-muted">
              {isHi
                ? "समय देखने के लिए एक बार सीटिंग हल करें।"
                : "Run Solve Seating to inspect measured stage timings."}
            </p>
          ) : (
            <div className="cost-list">
              {stageRows.map((row) => (
                <div key={row.label} className="cost-row aws-timing-row">
                  <span className="cost-row-label">{row.label}</span>
                  <div className="cost-bar-track">
                    <div className="cost-bar-fill" style={{ width: `${row.pct}%` }} />
                  </div>
                  <span className="cost-row-val tabular">{Math.round(row.ms)} ms</span>
                </div>
              ))}
            </div>
          )}
          <div className="aws-arn-box">
            <span className="aws-arn-label">Step Functions execution (console link text)</span>
            {consoleHref ? (
              <a href={consoleHref} target="_blank" rel="noreferrer" className="aws-arn-link">
                <span className="aws-arn-text">{effectiveArn}</span>
                <ExternalLink size={12} aria-hidden="true" />
              </a>
            ) : (
              <span className="aws-muted aws-arn-text">
                {effectiveArn || smHint || "https://ap-south-1.console.aws.amazon.com/states/home?region=ap-south-1"}
              </span>
            )}
          </div>
        </div>

        <div className="aws-subcard">
          <div className="aws-cost-head">
            <h3 className="aws-subcard-title">
              {isHi ? "प्रति सॉल्व लागत (अनुमान)" : "Per-solve cost (estimate)"}
            </h3>
            <span className="pill pill-marigold">{cost.label}</span>
          </div>
          <table className="compare-table aws-cost-table">
            <thead>
              <tr>
                <th scope="col">Service</th>
                <th scope="col">Usage</th>
                <th scope="col">Est. USD</th>
              </tr>
            </thead>
            <tbody>
              {cost.items.map((item) => (
                <tr key={item.service}>
                  <td>
                    <div>{item.service}</div>
                    <div className="aws-formula-sub">{item.formula}</div>
                  </td>
                  <td className="tabular">{item.usage}</td>
                  <td className="tabular">${item.usd.toFixed(6)}</td>
                </tr>
              ))}
              <tr className="aws-total-row">
                <td colSpan={2}>Total per solve (estimate)</td>
                <td className="tabular">${cost.totalPerSolveUsd.toFixed(5)}</td>
              </tr>
            </tbody>
          </table>
          <p className="aws-formula-note">{cost.formulaSummary}</p>
        </div>
      </div>
    </section>
  );
}
