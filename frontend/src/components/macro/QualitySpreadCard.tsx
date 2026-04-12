import type { QualitySpreadData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: QualitySpreadData;
}

const SIGNAL_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  EUPHORIA: "red",
  COMPLACENT: "amber",
  CAUTIOUS: "light-green",
  FEAR: "green",
  CRISIS: "green",
  UNKNOWN: "neutral",
};

const SIGNAL_LABEL: Record<string, string> = {
  EUPHORIA: "Euphoria",
  COMPLACENT: "Complacent",
  CAUTIOUS: "Cautious",
  FEAR: "Fear",
  CRISIS: "Crisis",
  UNKNOWN: "No Data",
};

function fmtSpread(v: number | null): string {
  if (v === null) return "—";
  const sign = v > 0 ? "+" : "";
  return `${sign}${v.toFixed(3)}%`;
}

export default function QualitySpreadCard({ data }: Props) {
  const history = data.history;
  const values = history.map((h) => h.value);
  const max = Math.max(...(values.length ? values : [0]));
  const min = Math.min(...(values.length ? values : [0]));
  const range = max - min || 1;
  const w = values.length;

  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Munger Quality Spread (BAA-AAA)</h4>
        <MetricBadge
          label={SIGNAL_LABEL[data.signal] ?? data.signal}
          variant={SIGNAL_VARIANT[data.signal] ?? "neutral"}
        />
      </div>
      <div className="macro-card__big-number">
        {data.spread !== null ? `${data.spread.toFixed(2)}%` : "—"}
      </div>
      <p className="macro-card__desc">{data.description}</p>

      {values.length > 1 && (
        <svg className="cb-chart" viewBox={`0 0 ${w} 50`} preserveAspectRatio="none">
          <defs>
            <linearGradient id="grad-qs" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--amber)" stopOpacity="0.25" />
              <stop offset="100%" stopColor="var(--amber)" stopOpacity="0.02" />
            </linearGradient>
          </defs>
          <polygon
            fill="url(#grad-qs)"
            points={`0,50 ${values.map((v, i) => `${i},${50 - ((v - min) / range) * 46}`).join(" ")} ${w - 1},50`}
          />
          <polyline
            fill="none"
            stroke="var(--amber)"
            strokeWidth="1.2"
            points={values.map((v, i) => `${i},${50 - ((v - min) / range) * 46}`).join(" ")}
          />
          {data.mean_10y !== null && (
            <line
              x1="0"
              y1={50 - ((data.mean_10y - min) / range) * 46}
              x2={w}
              y2={50 - ((data.mean_10y - min) / range) * 46}
              stroke="var(--text-muted)"
              strokeWidth="0.8"
              strokeDasharray="4 3"
            />
          )}
        </svg>
      )}

      <div className="macro-card__details">
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">BAA Yield</span>
          <span className="macro-card__detail-value">
            {data.baa_yield !== null ? `${data.baa_yield}%` : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">AAA Yield</span>
          <span className="macro-card__detail-value">
            {data.aaa_yield !== null ? `${data.aaa_yield}%` : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">10Y Mean</span>
          <span className="macro-card__detail-value">
            {data.mean_10y !== null ? `${data.mean_10y}%` : "—"}
          </span>
        </div>
        {data.percentile !== null && (
          <div className="macro-card__detail">
            <span className="macro-card__detail-label">Percentile</span>
            <span className="macro-card__detail-value">{data.percentile}th</span>
          </div>
        )}
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">1M Chg</span>
          <span className="macro-card__detail-value" style={{
            color: data.change_1m !== null && data.change_1m > 0
              ? "var(--red)" : data.change_1m !== null && data.change_1m < 0
              ? "var(--green-bright)" : undefined
          }}>
            {fmtSpread(data.change_1m)}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">3M Chg</span>
          <span className="macro-card__detail-value" style={{
            color: data.change_3m !== null && data.change_3m > 0
              ? "var(--red)" : data.change_3m !== null && data.change_3m < 0
              ? "var(--green-bright)" : undefined
          }}>
            {fmtSpread(data.change_3m)}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">1Y Chg</span>
          <span className="macro-card__detail-value" style={{
            color: data.change_1y !== null && data.change_1y > 0
              ? "var(--red)" : data.change_1y !== null && data.change_1y < 0
              ? "var(--green-bright)" : undefined
          }}>
            {fmtSpread(data.change_1y)}
          </span>
        </div>
      </div>
    </div>
  );
}
