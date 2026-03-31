import { useState } from "react";
import type { CapitalFlowData, WeeklyFlow } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";
import "./CapitalFlowPanel.css";

interface Props {
  data: CapitalFlowData;
}

const REGIME_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  RISK_ON: "green",
  REFLATION: "light-green",
  ROTATION: "neutral",
  RISK_OFF: "amber",
  DEFLATION: "amber",
  DOLLAR_SQUEEZE: "red",
  STAGFLATION: "red",
  COMMODITY_SUPERCYCLE: "light-green",
};

const DIR_ARROW: Record<string, string> = {
  UP: "\u25B2",
  DOWN: "\u25BC",
  FLAT: "\u25C6",
  INFLOW: "\u25B2",
  OUTFLOW: "\u25BC",
  NEUTRAL: "\u25C6",
};

const DIR_CLASS: Record<string, string> = {
  UP: "flow-up",
  DOWN: "flow-down",
  FLAT: "flow-flat",
  INFLOW: "flow-up",
  OUTFLOW: "flow-down",
  NEUTRAL: "flow-flat",
};

function perfColor(val: number | null): string {
  if (val === null) return "var(--text-muted)";
  if (val > 2) return "var(--green-bright)";
  if (val > 0) return "var(--green)";
  if (val < -2) return "var(--red)";
  if (val < 0) return "var(--red-soft)";
  return "var(--text-muted)";
}

function heatColor(val: number | null): string {
  if (val === null) return "transparent";
  const base = { r: 28, g: 33, b: 40 };
  if (val > 0) {
    const t = Math.min(val / 8, 1);
    return `rgb(${base.r}, ${base.g + Math.round(t * 140)}, ${base.b + Math.round(t * 40)})`;
  } else {
    const t = Math.min(Math.abs(val) / 8, 1);
    return `rgb(${base.r + Math.round(t * 140)}, ${base.g + Math.round(t * 20)}, ${base.b})`;
  }
}

export default function CapitalFlowPanel({ data }: Props) {
  const [period, setPeriod] = useState<"1W" | "1M" | "3M">("1M");

  const regime = data.regime;
  const classPerf = data.class_performance[period] || {};
  const regions = period === "3M" ? data.regions_3m : data.regions_1m;

  return (
    <div className="capital-flow-panel">
      {/* Regime Badge */}
      <div className="cf-regime-row">
        <MetricBadge
          label={regime.regime.replace(/_/g, " ")}
          variant={REGIME_VARIANT[regime.regime] || "neutral"}
        />
        <div className="cf-period-toggle">
          {(["1W", "1M", "3M"] as const).map((p) => (
            <button
              key={p}
              className={`cf-period-btn ${period === p ? "active" : ""}`}
              onClick={() => setPeriod(p)}
            >
              {p}
            </button>
          ))}
        </div>
      </div>
      <p className="cf-regime-desc">{regime.description}</p>

      {/* Multi-period regime comparison */}
      <div className="cf-regime-multi">
        {Object.entries(data.regimes).map(([p, r]) => (
          <div key={p} className="cf-regime-chip">
            <span className="cf-regime-period">{p}</span>
            <MetricBadge
              label={r.regime.replace(/_/g, " ")}
              variant={REGIME_VARIANT[r.regime] || "neutral"}
            />
          </div>
        ))}
      </div>

      {/* Asset Class Performance */}
      <div className="cf-section">
        <h4 className="cf-section-title">Asset Class Performance ({period})</h4>
        <div className="cf-class-grid">
          {Object.entries(classPerf).map(([cls, perf]) => (
            <div key={cls} className="cf-class-card">
              <div className="cf-class-name">{cls}</div>
              <div className={`cf-class-perf ${DIR_CLASS[perf.direction]}`}>
                <span className="cf-class-arrow">{DIR_ARROW[perf.direction]}</span>
                <span style={{ color: perfColor(perf.performance) }}>
                  {perf.performance !== null ? `${perf.performance > 0 ? "+" : ""}${perf.performance}%` : "—"}
                </span>
              </div>
              <div className="cf-class-direction">{perf.direction}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Weekly Flow Heatmap */}
      <div className="cf-section">
        <h4 className="cf-section-title">Weekly Capital Flows (12 weeks)</h4>
        <div className="cf-heatmap">
          <div className="cf-heatmap-header">
            <div className="cf-heatmap-label">Week</div>
            <div className="cf-heatmap-col">Equities</div>
            <div className="cf-heatmap-col">Bonds</div>
            <div className="cf-heatmap-col">Commodities</div>
            <div className="cf-heatmap-col">USD</div>
          </div>
          {data.weekly_flows.map((w, i) => (
            <div key={i} className="cf-heatmap-row">
              <div className="cf-heatmap-label">{w.week === 0 ? "Now" : `W${w.week}`}</div>
              {(["equities", "bonds", "commodities", "usd"] as const).map((cls) => (
                <div
                  key={cls}
                  className="cf-heatmap-cell"
                  style={{ backgroundColor: heatColor(w[cls]) }}
                  title={w[cls] !== null ? `${w[cls]}%` : "—"}
                >
                  {w[cls] !== null ? `${w[cls] > 0 ? "+" : ""}${w[cls].toFixed(1)}` : "—"}
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>

      {/* Regional Rotation */}
      <div className="cf-section">
        <h4 className="cf-section-title">Regional Capital Rotation ({period === "3M" ? "3M" : "1M"})</h4>
        <div className="cf-region-grid">
          {regions.map((r) => (
            <div key={r.region} className={`cf-region-card ${DIR_CLASS[r.direction]}`}>
              <div className="cf-region-name">{r.region}</div>
              <div className="cf-region-perf" style={{ color: perfColor(r.performance) }}>
                {r.performance > 0 ? "+" : ""}{r.performance}%
              </div>
              <div className="cf-region-vs">
                vs global: <span style={{ color: perfColor(r.vs_global) }}>
                  {r.vs_global > 0 ? "+" : ""}{r.vs_global}%
                </span>
              </div>
              <div className={`cf-region-flow ${DIR_CLASS[r.direction]}`}>
                {DIR_ARROW[r.direction]} {r.direction}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Commodity Breakdown */}
      {data.commodity_breakdown.length > 0 && (
        <div className="cf-section">
          <h4 className="cf-section-title">Commodity Breakdown (1M)</h4>
          <div className="cf-commodity-grid">
            {data.commodity_breakdown.map((c) => (
              <div key={c.sub_class} className="cf-commodity-card">
                <div className="cf-commodity-name">{c.sub_class}</div>
                <div className={`cf-commodity-perf ${DIR_CLASS[c.direction]}`}>
                  <span style={{ color: perfColor(c.performance) }}>
                    {c.performance > 0 ? "+" : ""}{c.performance}%
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
