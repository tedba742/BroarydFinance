import type { M2Data } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: M2Data;
}

const SIGNAL_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  FLOOD: "green",
  EXPANDING: "light-green",
  SLOW: "amber",
  FLAT: "amber",
  CONTRACTING: "red",
  UNKNOWN: "neutral",
};

const SIGNAL_LABEL: Record<string, string> = {
  FLOOD: "Liquidity Flood",
  EXPANDING: "Expanding",
  SLOW: "Slow Growth",
  FLAT: "Flat",
  CONTRACTING: "Contracting",
  UNKNOWN: "No Data",
};

export default function M2Card({ data }: Props) {
  const history = data.history;
  const values = history.map((h) => h.value);
  const max = Math.max(...(values.length ? values : [0]));
  const min = Math.min(...(values.length ? values : [0]));
  const range = max - min || 1;
  const w = values.length;

  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">M2 Money Supply</h4>
        <MetricBadge
          label={SIGNAL_LABEL[data.signal] ?? data.signal}
          variant={SIGNAL_VARIANT[data.signal] ?? "neutral"}
        />
      </div>
      <div className="macro-card__big-number">
        {data.level_t !== null ? `$${data.level_t}T` : "—"}
      </div>
      <p className="macro-card__desc">{data.description}</p>

      {values.length > 1 && (
        <svg className="cb-chart" viewBox={`0 0 ${w} 50`} preserveAspectRatio="none">
          <defs>
            <linearGradient id="grad-m2" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--accent-blue)" stopOpacity="0.25" />
              <stop offset="100%" stopColor="var(--accent-blue)" stopOpacity="0.02" />
            </linearGradient>
          </defs>
          <polygon
            fill="url(#grad-m2)"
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

      <div className="macro-card__details">
        {data.yoy_pct !== null && (
          <div className="macro-card__detail">
            <span className="macro-card__detail-label">YoY Growth</span>
            <span className="macro-card__detail-value" style={{
              color: data.yoy_pct > 0 ? "var(--green-bright)" : "var(--red)"
            }}>
              {data.yoy_pct > 0 ? "+" : ""}{data.yoy_pct}%
            </span>
          </div>
        )}
        {data.mom_pct !== null && (
          <div className="macro-card__detail">
            <span className="macro-card__detail-label">MoM</span>
            <span className="macro-card__detail-value">
              {data.mom_pct > 0 ? "+" : ""}{data.mom_pct}%
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
