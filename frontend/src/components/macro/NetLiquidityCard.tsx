import type { NetLiquidityData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: NetLiquidityData;
}

const SIGNAL_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  SURGING: "green",
  EXPANDING: "light-green",
  FLAT: "amber",
  DRAINING: "red",
  PLUNGING: "red",
  UNKNOWN: "neutral",
};

const SIGNAL_LABEL: Record<string, string> = {
  SURGING: "Surging",
  EXPANDING: "Expanding",
  FLAT: "Flat",
  DRAINING: "Draining",
  PLUNGING: "Plunging",
  UNKNOWN: "No Data",
};

function fmtChange(v: number | null): JSX.Element {
  if (v === null) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const color = v > 0 ? "var(--green-bright)" : v < 0 ? "var(--red)" : "var(--text-muted)";
  const sign = v > 0 ? "+" : "";
  return <span style={{ color }}>{sign}{v.toFixed(2)}T</span>;
}

export default function NetLiquidityCard({ data }: Props) {
  const history = data.history;
  const values = history.map((h) => h.value);
  const max = Math.max(...(values.length ? values : [0]));
  const min = Math.min(...(values.length ? values : [0]));
  const range = max - min || 1;
  const w = values.length;

  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Druckenmiller Net Liquidity</h4>
        <MetricBadge
          label={SIGNAL_LABEL[data.signal] ?? data.signal}
          variant={SIGNAL_VARIANT[data.signal] ?? "neutral"}
        />
      </div>
      <div className="macro-card__big-number">
        {data.net_liquidity_t !== null ? `$${data.net_liquidity_t.toFixed(2)}T` : "—"}
      </div>
      <p className="macro-card__desc">{data.description}</p>

      {values.length > 1 && (
        <svg className="cb-chart" viewBox={`0 0 ${w} 50`} preserveAspectRatio="none">
          <defs>
            <linearGradient id="grad-nl" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--accent-blue)" stopOpacity="0.25" />
              <stop offset="100%" stopColor="var(--accent-blue)" stopOpacity="0.02" />
            </linearGradient>
          </defs>
          <polygon
            fill="url(#grad-nl)"
            points={`0,50 ${values.map((v, i) => `${i},${50 - ((v - min) / range) * 46}`).join(" ")} ${w - 1},50`}
          />
          <polyline
            fill="none"
            stroke="var(--accent-blue)"
            strokeWidth="1.2"
            points={values.map((v, i) => `${i},${50 - ((v - min) / range) * 46}`).join(" ")}
          />
        </svg>
      )}

      {/* Component breakdown */}
      <div className="cb-grid" style={{ marginBottom: 16 }}>
        <div className="cb-section">
          <span className="cb-section__label">Fed Balance Sheet</span>
          <span className="cb-section__value" style={{ fontSize: 18 }}>
            {data.fed_bs_t !== null ? `$${data.fed_bs_t}T` : "—"}
          </span>
        </div>
        <div style={{ display: "flex", gap: 20 }}>
          <div className="cb-section">
            <span className="cb-section__label">TGA (drain)</span>
            <span className="cb-section__value" style={{ fontSize: 18, color: "var(--red)" }}>
              {data.tga_t !== null ? `−$${data.tga_t}T` : "—"}
            </span>
          </div>
          <div className="cb-section">
            <span className="cb-section__label">RRP (drain)</span>
            <span className="cb-section__value" style={{ fontSize: 18, color: "var(--red)" }}>
              {data.rrp_t !== null ? `−$${data.rrp_t}T` : "—"}
            </span>
          </div>
        </div>
      </div>

      <div className="macro-card__details">
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">1M Change</span>
          <span className="macro-card__detail-value">{fmtChange(data.change_1m_t)}</span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">3M Change</span>
          <span className="macro-card__detail-value">{fmtChange(data.change_3m_t)}</span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">1Y Change</span>
          <span className="macro-card__detail-value">{fmtChange(data.change_1y_t)}</span>
        </div>
        {data.from_peak_pct !== null && (
          <div className="macro-card__detail">
            <span className="macro-card__detail-label">From Peak</span>
            <span className="macro-card__detail-value" style={{
              color: data.from_peak_pct < 0 ? "var(--red)" : "var(--green-bright)"
            }}>
              {data.from_peak_pct}%
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
