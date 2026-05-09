import type { MoneyVelocityData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: MoneyVelocityData;
}

const SIGNAL_V: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  ACCELERATING: "green",
  STABLE: "light-green",
  DECELERATING: "amber",
  STALLING: "red",
  UNKNOWN: "neutral",
};

function fmtPct(v: number | null): JSX.Element {
  if (v === null || v === undefined) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const color = v >= 0 ? "var(--green-bright)" : "var(--red)";
  return <span style={{ color }}>{v >= 0 ? "+" : ""}{v.toFixed(2)}</span>;
}

export default function MoneyVelocityCard({ data }: Props) {
  const vals = (data.history ?? []).map((h) => h.value);
  const max = Math.max(...vals, 1.5);
  const min = Math.min(...vals, 0.8);
  const range = max - min || 1;
  const w = vals.length;
  const sig = data.signal ?? "UNKNOWN";

  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Money Velocity (M2V)</h4>
        <MetricBadge
          label={sig.replace(/_/g, " ")}
          variant={SIGNAL_V[sig] ?? "neutral"}
        />
      </div>

      <div style={{ display: "flex", alignItems: "baseline", gap: 8, marginBottom: 4 }}>
        <span className="macro-card__big-number" style={{ marginBottom: 0 }}>
          {data.velocity !== null ? data.velocity.toFixed(3) : "—"}
        </span>
        <span style={{ fontSize: 13, color: "var(--text-muted)" }}>
          trend: <span style={{ fontWeight: 600, color: data.trend === "UP" ? "var(--green-bright)" : data.trend === "DOWN" ? "var(--red)" : "var(--text-secondary)" }}>
            {data.trend === "UP" ? "\u2191" : data.trend === "DOWN" ? "\u2193" : "\u2192"} {data.trend}
          </span>
        </span>
      </div>

      <p className="macro-card__desc">{data.description}</p>

      <div className="macro-card__details" style={{ marginBottom: 12 }}>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">QoQ Change</span>
          <span className="macro-card__detail-value">{fmtPct(data.change_qoq)}</span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">YoY Change</span>
          <span className="macro-card__detail-value">{fmtPct(data.change_yoy)}</span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">Previous Qtr</span>
          <span className="macro-card__detail-value">
            {data.prev_quarter !== null ? data.prev_quarter.toFixed(3) : "—"}
          </span>
        </div>
      </div>

      {data.m2_growth_adjusted && (
        <p style={{ fontSize: 11, color: "var(--amber)", margin: "0 0 8px", lineHeight: 1.5, fontStyle: "italic" }}>
          {data.m2_growth_adjusted}
        </p>
      )}

      {/* Chart */}
      {vals.length > 2 && (
        <svg viewBox={`0 0 ${w} 60`} preserveAspectRatio="none" style={{ height: 48, width: "100%" }}>
          <defs>
            <linearGradient id="grad-mv" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--accent-blue)" stopOpacity="0.15" />
              <stop offset="100%" stopColor="var(--accent-blue)" stopOpacity="0.02" />
            </linearGradient>
          </defs>
          {/* Reference line at 1.0 */}
          <line x1="0" y1={60 - ((1.0 - min) / range) * 56} x2={w} y2={60 - ((1.0 - min) / range) * 56}
            stroke="var(--text-muted)" strokeWidth="0.5" strokeDasharray="3 3" />
          <polygon
            fill="url(#grad-mv)"
            points={`0,60 ${vals.map((v, i) => `${i},${60 - ((v - min) / range) * 56}`).join(" ")} ${w - 1},60`}
          />
          <polyline fill="none" stroke="var(--accent-blue)" strokeWidth="1.5"
            points={vals.map((v, i) => `${i},${60 - ((v - min) / range) * 56}`).join(" ")} />
        </svg>
      )}
    </div>
  );
}
