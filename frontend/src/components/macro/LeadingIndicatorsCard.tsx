import type { LeadingIndicatorsData, LeadingIndicatorEntry } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: LeadingIndicatorsData;
}

const SIGNAL_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  EXPANSION: "green",
  STRONG: "green",
  VERY_LOOSE: "green",
  STABLE: "light-green",
  NORMAL: "light-green",
  LOOSE: "light-green",
  NEUTRAL: "amber",
  SLOWING: "amber",
  WEAKENING: "amber",
  TIGHT: "red",
  VERY_TIGHT: "red",
  CONTRACTION: "red",
  RECESSION_WARNING: "red",
  UNKNOWN: "neutral",
};

function IndicatorSection({
  label,
  entry,
  unit,
}: {
  label: string;
  entry: LeadingIndicatorEntry;
  unit: string;
}) {
  const history = entry.history ?? [];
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
          label={(entry.signal ?? "UNKNOWN").replace(/_/g, " ")}
          variant={SIGNAL_VARIANT[entry.signal ?? "UNKNOWN"] ?? "neutral"}
        />
      </div>
      <div className="regime-signal__value">
        {entry.value !== null ? `${entry.value}${unit}` : "—"}
        {entry.yoy_pct != null && (
          <span style={{ fontSize: 12, color: "var(--text-muted)", marginLeft: 8 }}>
            YoY: {entry.yoy_pct > 0 ? "+" : ""}{entry.yoy_pct}%
          </span>
        )}
        {entry.mom_pct != null && (
          <span style={{ fontSize: 12, color: "var(--text-muted)", marginLeft: 8 }}>
            MoM: {entry.mom_pct > 0 ? "+" : ""}{entry.mom_pct}%
          </span>
        )}
      </div>
      {w > 1 && (
        <svg className="regime-sparkline" viewBox={`0 0 ${w} 30`} preserveAspectRatio="none">
          <polyline
            fill="none"
            stroke="var(--accent-blue)"
            strokeWidth="1.2"
            points={values.map((v, i) => `${i},${30 - ((v - min) / range) * 28}`).join(" ")}
          />
        </svg>
      )}
      <span className="regime-signal__context">{entry.description}</span>
    </div>
  );
}

export default function LeadingIndicatorsCard({ data }: Props) {
  if (data.error) return null;

  return (
    <div className="macro-card">
      <h4 className="macro-card__title" style={{ marginBottom: 16 }}>
        Leading Economic Indicators
      </h4>
      <div className="regime-signals">
        <IndicatorSection label="Building Permits" entry={data.building_permits} unit="K" />
        <IndicatorSection label="Avg Weekly Hours (Mfg)" entry={data.manufacturing_hours} unit="h" />
        <IndicatorSection label="Durable Goods Orders" entry={data.durable_goods_orders} unit="B" />
        <IndicatorSection label="Financial Conditions (NFCI)" entry={data.financial_conditions} unit="" />
        <IndicatorSection label="Retail Sales" entry={data.retail_sales} unit="B" />
      </div>
    </div>
  );
}
