import type { InflationData, InflationEntry } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: InflationData;
}

const SIGNAL_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  HOT: "red",
  ELEVATED: "amber",
  TARGET: "green",
  LOW: "light-green",
  DEFLATION: "red",
  HIGH: "red",
  ANCHORED: "green",
  DEFLATION_RISK: "red",
  RESTRICTIVE: "red",
  POSITIVE: "light-green",
  NEUTRAL: "amber",
  NEGATIVE: "green",
  UNKNOWN: "neutral",
};

function SignalSection({ label, entry, unit, useYoY }: { label: string; entry: InflationEntry; unit: string; useYoY?: boolean }) {
  const history = entry.history;
  const values = history.map((h) => h.value);
  const max = Math.max(...(values.length ? values : [0]));
  const min = Math.min(...(values.length ? values : [0]));
  const range = max - min || 1;
  const w = values.length;

  return (
    <div className="regime-signal">
      <div className="regime-signal__header">
        <span className="regime-signal__name">{label}</span>
        <MetricBadge
          label={entry.signal.replace("_", " ")}
          variant={SIGNAL_VARIANT[entry.signal] ?? "neutral"}
        />
      </div>
      <div className="regime-signal__value">
        {useYoY
          ? (entry.yoy_pct != null ? `${entry.yoy_pct}%` : "—")
          : (entry.value !== null ? `${entry.value}${unit}` : "—")}
      </div>
      {values.length > 1 && (
        <svg className="regime-sparkline" viewBox={`0 0 ${w} 30`} preserveAspectRatio="none">
          <polyline
            fill="none"
            stroke="var(--accent-blue)"
            strokeWidth="1.2"
            points={values.map((v, i) => `${i},${30 - ((v - min) / range) * 28}`).join(" ")}
          />
        </svg>
      )}
      {!useYoY && entry.yoy_pct != null && (
        <div className="regime-signal__sub">
          <span>YoY: <span style={{
            color: entry.yoy_pct >= 0 ? "var(--red)" : "var(--green-bright)"
          }}>{entry.yoy_pct > 0 ? "+" : ""}{entry.yoy_pct}%</span></span>
        </div>
      )}
      <span className="regime-signal__context">{entry.description}</span>
    </div>
  );
}

export default function InflationCard({ data }: Props) {
  return (
    <div className="macro-card">
      <h4 className="macro-card__title" style={{ marginBottom: 16 }}>Inflation & Real Yields</h4>
      <div className="regime-signals">
        <SignalSection label="CPI Inflation" entry={data.cpi} unit="" useYoY />
        <SignalSection label="5Y Breakeven Inflation" entry={data.breakeven_5y} unit="%" />
        <SignalSection label="Real 10Y Yield (TIPS)" entry={data.real_yield_10y} unit="%" />
      </div>
    </div>
  );
}
