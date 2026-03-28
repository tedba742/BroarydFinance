import type { ERPDataPoint, ERPSignal } from "../../types/erp";
import MetricBadge from "../shared/MetricBadge";
import "./ERPPanel.css";

interface Props {
  data: ERPDataPoint;
}

const FLAG: Record<string, string> = {
  US: "🇺🇸", DE: "🇩🇪", FR: "🇫🇷", SE: "🇸🇪", JP: "🇯🇵", UK: "🇬🇧", CA: "🇨🇦",
};

const SIGNAL_COLOR: Record<ERPSignal, string> = {
  GREEN:       "var(--green-bright)",
  LIGHT_GREEN: "var(--green-light)",
  AMBER:       "var(--amber)",
  RED:         "var(--red)",
  UNKNOWN:     "var(--text-muted)",
};

const SIGNAL_BADGE: Record<ERPSignal, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  GREEN:       "green",
  LIGHT_GREEN: "light-green",
  AMBER:       "amber",
  RED:         "red",
  UNKNOWN:     "neutral",
};

const SIGNAL_LABEL: Record<ERPSignal, string> = {
  GREEN:       "Stocks Attractive",
  LIGHT_GREEN: "Above Average",
  AMBER:       "Below Average",
  RED:         "Bonds Beat Stocks",
  UNKNOWN:     "Insufficient Data",
};

function fmt(v: number | null, decimals = 2, suffix = "%"): string {
  if (v === null) return "—";
  return `${v.toFixed(decimals)}${suffix}`;
}

export default function ERPPanel({ data }: Props) {
  const borderColor = SIGNAL_COLOR[data.signal];

  return (
    <div className="erp-panel" style={{ borderLeftColor: borderColor }}>
      <div className="erp-panel__header">
        <span className="erp-panel__flag">{FLAG[data.country] ?? data.country}</span>
        <span className="erp-panel__name">{data.index_name}</span>
        <MetricBadge label={SIGNAL_LABEL[data.signal]} variant={SIGNAL_BADGE[data.signal]} />
      </div>

      <div className="erp-panel__erp" style={{ color: borderColor }}>
        {data.erp !== null ? (
          <>
            <span className="erp-panel__erp-value">{data.erp > 0 ? "+" : ""}{data.erp.toFixed(2)}%</span>
            <span className="erp-panel__erp-label"> ERP</span>
          </>
        ) : (
          <span className="erp-panel__erp-value" style={{ color: "var(--text-muted)" }}>—</span>
        )}
      </div>

      <div className="erp-panel__grid">
        <div className="erp-panel__metric">
          <span className="erp-panel__metric-label">P/E Ratio</span>
          <span className="erp-panel__metric-value">{fmt(data.pe_ratio, 1, "x")}</span>
        </div>
        <div className="erp-panel__metric">
          <span className="erp-panel__metric-label">Earnings Yield</span>
          <span className="erp-panel__metric-value">{fmt(data.earnings_yield)}</span>
        </div>
        <div className="erp-panel__metric">
          <span className="erp-panel__metric-label">10Y Bond Yield</span>
          <span className="erp-panel__metric-value">{fmt(data.bond_yield_10y)}</span>
        </div>
        <div className="erp-panel__metric">
          <span className="erp-panel__metric-label">Hist. Avg ERP</span>
          <span className="erp-panel__metric-value">{fmt(data.historical_avg_erp)}</span>
        </div>
      </div>

      <div className="erp-panel__badges">
        {data.tina_active && (
          <MetricBadge label="TINA Regime" variant="blue" />
        )}
        {data.duration_warning && (
          <MetricBadge label="Rate Sensitive" variant="amber" />
        )}
      </div>
    </div>
  );
}
