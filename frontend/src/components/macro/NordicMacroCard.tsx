import type { NordicMacroData, NordicIndicator } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: NordicMacroData;
}

const SIGNAL_V: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  EXPANSION: "green",
  STRONG: "green",
  NORMAL: "green",
  LOW: "green",
  STABLE: "light-green",
  ON_TARGET: "light-green",
  MODERATE: "light-green",
  SLOWING: "amber",
  ELEVATED: "amber",
  ABOVE_TARGET: "amber",
  CONTRACTION: "red",
  HIGH: "red",
  RECESSION: "red",
  UNKNOWN: "neutral",
};

const FLAG: Record<string, string> = {
  sweden: "\u{1F1F8}\u{1F1EA}",
  norway: "\u{1F1F3}\u{1F1F4}",
};

function MiniChart({ history, color }: { history?: { date: string; value: number }[]; color: string }) {
  if (!history || history.length < 2) return null;
  const vals = history.map((h) => h.value);
  const max = Math.max(...vals);
  const min = Math.min(...vals);
  const range = max - min || 1;
  const w = vals.length;
  return (
    <svg viewBox={`0 0 ${w} 36`} preserveAspectRatio="none" style={{ height: 28, width: "100%" }}>
      <polyline fill="none" stroke={color} strokeWidth="1.2"
        points={vals.map((v, i) => `${i},${36 - ((v - min) / range) * 32}`).join(" ")} />
    </svg>
  );
}

function IndicatorRow({ label, ind, color }: { label: string; ind: NordicIndicator; color: string }) {
  const signal = ind.signal ?? "UNKNOWN";
  return (
    <div className="regime-signal">
      <div className="regime-signal__header">
        <span className="regime-signal__name">{label}</span>
        <MetricBadge label={signal.replace(/_/g, " ")} variant={SIGNAL_V[signal] ?? "neutral"} />
      </div>
      <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
        <span style={{ fontSize: 20, fontWeight: 700, fontVariantNumeric: "tabular-nums" }}>
          {ind.value !== null ? (typeof ind.value === "number" ? ind.value.toFixed(1) : ind.value) : "—"}
        </span>
        {ind.yoy_pct !== undefined && ind.yoy_pct !== null && (
          <span style={{ fontSize: 12, color: ind.yoy_pct >= 0 ? "var(--green-bright)" : "var(--red)" }}>
            YoY {ind.yoy_pct >= 0 ? "+" : ""}{ind.yoy_pct.toFixed(1)}%
          </span>
        )}
      </div>
      <MiniChart history={ind.history} color={color} />
    </div>
  );
}

const OUTLOOK_V: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  EXPANSION: "green",
  STABLE: "light-green",
  SLOWING: "amber",
  CONTRACTION: "red",
};

export default function NordicMacroCard({ data }: Props) {
  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Nordic Macro</h4>
        <MetricBadge
          label={data.nordic_outlook.replace(/_/g, " ")}
          variant={OUTLOOK_V[data.nordic_outlook] ?? "neutral"}
        />
      </div>
      <p className="macro-card__desc">{data.description}</p>

      {/* Sweden */}
      <h5 style={{ fontSize: 13, fontWeight: 700, margin: "12px 0 8px", color: "var(--text-primary)" }}>
        {FLAG.sweden} Sweden
      </h5>
      <div className="regime-signals">
        {data.sweden.cpif && <IndicatorRow label="CPIF Inflation" ind={data.sweden.cpif} color="var(--amber)" />}
        {data.sweden.unemployment && <IndicatorRow label="Unemployment" ind={data.sweden.unemployment} color="var(--red)" />}
        {data.sweden.gdp_growth && <IndicatorRow label="Real GDP Growth" ind={data.sweden.gdp_growth} color="var(--green-bright)" />}
        {data.sweden.policy_rate && <IndicatorRow label="Riksbank Policy Rate" ind={data.sweden.policy_rate} color="var(--accent-blue)" />}
      </div>

      {/* Norway */}
      <h5 style={{ fontSize: 13, fontWeight: 700, margin: "16px 0 8px", color: "var(--text-primary)" }}>
        {FLAG.norway} Norway
      </h5>
      <div className="regime-signals">
        {data.norway.industrial_production && (
          <IndicatorRow label="Industrial Production" ind={data.norway.industrial_production} color="var(--accent-blue)" />
        )}
      </div>
    </div>
  );
}
