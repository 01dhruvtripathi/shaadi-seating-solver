import { useMemo } from "react";
import { BarChart3, X } from "lucide-react";
import type { Guest, Table } from "../types";
import { compareWithNaive } from "../utils/naiveBaseline";

export interface ComparePanelProps {
  lang: "en" | "hi";
  guests: Guest[];
  tables: Table[];
  solverAssignment: Record<string, string>;
  frozenIds?: Iterable<string>;
  onClose?: () => void;
}

export function ComparePanel({
  lang,
  guests,
  tables,
  solverAssignment,
  frozenIds,
  onClose,
}: ComparePanelProps) {
  const isHi = lang === "hi";
  const comparison = useMemo(
    () => compareWithNaive(guests, tables, solverAssignment, frozenIds),
    [guests, tables, solverAssignment, frozenIds],
  );

  const metrics = useMemo(
    () => [
      {
        key: "rules",
        label: isHi ? "नियम टूटे" : "Rules broken",
        naive: comparison.naive.rulesBroken,
        solver: comparison.solver.rulesBroken,
      },
      {
        key: "draughty",
        label: isHi ? "बुज़ुर्ग हवादार" : "Elders draughty",
        naive: comparison.naive.eldersDraughty,
        solver: comparison.solver.eldersDraughty,
      },
      {
        key: "families",
        label: isHi ? "परिवार विभाजित" : "Families split",
        naive: comparison.naive.familiesSplit,
        solver: comparison.solver.familiesSplit,
      },
      {
        key: "wc",
        label: isHi ? "व्हीलचेयर ग़लत" : "WC misplaced",
        naive: comparison.naive.wcMisplacements,
        solver: comparison.solver.wcMisplacements,
      },
      {
        key: "minors",
        label: isHi ? "बच्चे बिना वयस्क" : "Minors solo",
        naive: comparison.naive.minorsWithoutGuardian,
        solver: comparison.solver.minorsWithoutGuardian,
      },
    ],
    [comparison, isHi],
  );

  const maxVal = Math.max(1, ...metrics.map((m) => Math.max(m.naive, m.solver)));
  const svgW = 540;
  const svgH = 200;
  const padL = 34;
  const padR = 14;
  const padT = 18;
  const padB = 46;
  const chartW = svgW - padL - padR;
  const chartH = svgH - padT - padB;
  const groupW = chartW / metrics.length;
  const barW = Math.min(26, groupW * 0.28);

  return (
    <section
      className="surface-card win-panel fade-in"
      aria-label={isHi ? "सरल सीटिंग से तुलना" : "Compare with simple list-order seating"}
    >
      <div className="win-panel-head">
        <div>
          <span className="win-eyebrow">
            <BarChart3 size={12} aria-hidden="true" />{" "}
            {isHi ? "लाइव ब्राउज़र तुलना" : "Live Browser Comparison"}
          </span>
          <h2 className="win-panel-title">
            {isHi ? "सरल लिस्ट-ऑर्डर बनाम सॉल्वर" : "Simple list-order seating vs Solver"}
          </h2>
          <p className="win-panel-sub">
            {isHi
              ? `वर्तमान ${guests.length} मेहमानों और ${tables.length} मेज़ों पर एक ही नियम-जांच से मापा गया।`
              : `Measured live with the same rule checker across all ${guests.length} guests and ${tables.length} tables.`}
          </p>
        </div>
        {onClose && (
          <button
            type="button"
            className="btn btn-ghost"
            aria-label={isHi ? "तुलना बंद करें" : "Close comparison panel"}
            onClick={onClose}
          >
            <X size={15} aria-hidden="true" />
          </button>
        )}
      </div>

      <div className="compare-grid">
        <div className="compare-chart-wrap">
          <div className="compare-legend">
            <span className="compare-legend-item">
              <span className="compare-swatch compare-swatch--naive" aria-hidden="true" />
              {isHi ? "सरल लिस्ट-ऑर्डर" : "Simple list-order"}
            </span>
            <span className="compare-legend-item">
              <span className="compare-swatch compare-swatch--solver" aria-hidden="true" />
              {isHi ? "सॉल्वर प्लान" : "Solver plan"}
            </span>
          </div>
          <svg
            viewBox={`0 0 ${svgW} ${svgH}`}
            className="compare-svg"
            role="img"
            aria-label={
              isHi
                ? "सरल सीटिंग और सॉल्वर के बीच नियम उल्लंघन तुलना बार चार्ट"
                : "Grouped bar chart comparing simple list-order seating versus Solver plan"
            }
          >
            {[0, 0.5, 1].map((tick) => {
              const y = padT + chartH - tick * chartH;
              const val = Math.round(maxVal * tick);
              return (
                <g key={tick}>
                  <line x1={padL} y1={y} x2={svgW - padR} y2={y} stroke="#E1D1BC" strokeDasharray="3 3" />
                  <text x={padL - 6} y={y + 4} textAnchor="end" fontSize="10" fill="#5F474B">
                    {val}
                  </text>
                </g>
              );
            })}
            {metrics.map((m, idx) => {
              const cx = padL + idx * groupW + groupW / 2;
              const nh = (m.naive / maxVal) * chartH;
              const sh = (m.solver / maxVal) * chartH;
              const ny = padT + chartH - nh;
              const sy = padT + chartH - sh;
              return (
                <g key={m.key}>
                  <rect
                    x={cx - barW - 3}
                    y={ny}
                    width={barW}
                    height={Math.max(m.naive > 0 ? 3 : 0, nh)}
                    rx="4"
                    fill="#9D3A4E"
                  />
                  <text
                    x={cx - barW / 2 - 3}
                    y={Math.max(11, ny - 4)}
                    textAnchor="middle"
                    fontSize="10"
                    fontWeight="700"
                    fill="#5C1A2A"
                  >
                    {m.naive}
                  </text>
                  <rect
                    x={cx + 3}
                    y={sy}
                    width={barW}
                    height={Math.max(m.solver > 0 ? 3 : 0, sh)}
                    rx="4"
                    fill="#1E523F"
                  />
                  <text
                    x={cx + barW / 2 + 3}
                    y={Math.max(11, sy - 4)}
                    textAnchor="middle"
                    fontSize="10"
                    fontWeight="700"
                    fill="#1E523F"
                  >
                    {m.solver}
                  </text>
                  <text
                    x={cx}
                    y={svgH - 22}
                    textAnchor="middle"
                    fontSize="10.5"
                    fontWeight="600"
                    fill="#2C181C"
                  >
                    {m.label}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>

        <div className="compare-table-wrap">
          <table className="compare-table">
            <thead>
              <tr>
                <th scope="col">{isHi ? "मापदंड" : "Metric"}</th>
                <th scope="col">{isHi ? "सरल" : "Simple"}</th>
                <th scope="col">{isHi ? "सॉल्वर" : "Solver"}</th>
              </tr>
            </thead>
            <tbody>
              {metrics.map((m) => (
                <tr key={m.key}>
                  <td>{m.label}</td>
                  <td className="tabular compare-num--bad">{m.naive}</td>
                  <td className={`tabular ${m.solver === 0 ? "compare-num--ok" : "compare-num--mid"}`}>
                    {m.solver}
                  </td>
                </tr>
              ))}
              <tr>
                <td>{isHi ? "बुज़ुर्ग गर्म मेज़ पर" : "Elders at warm tables"}</td>
                <td className="tabular">{comparison.naive.eldersWarm}</td>
                <td className="tabular compare-num--ok">{comparison.solver.eldersWarm}</td>
              </tr>
              <tr>
                <td>{isHi ? "अनबन एक मेज़ पर" : "Feuds at same table"}</td>
                <td className="tabular compare-num--bad">{comparison.naive.feuds}</td>
                <td className={`tabular ${comparison.solver.feuds === 0 ? "compare-num--ok" : "compare-num--bad"}`}>
                  {comparison.solver.feuds}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
