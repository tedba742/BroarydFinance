import type { DXYData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: DXYData;
}

const SIGNAL_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  VERY_WEAK: "green",
  WEAK: "light-green",
  NEUTRAL: "amber",
  STRONG: "red",
  UNKNOWN: "neutral",
};

const SIGNAL_LABEL: Record<string, string> = {
  VERY_WEAK: "Very Weak $",
  WEAK: "Weak $",
  NEUTRAL: "Neutral",
  STRONG: "Strong $",
  UNKNOWN: "No Data",
};

function fmtChange(v: number | null): JSX.Element {
  if (v === null) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const color = v >= 0 ? "var(--red)" : "var(--green-bright)";
  const sign = v >= 0 ? "+" : "";
  return <span style={{ color }}>{sign}{v.toFixed(2)}%</span>;
}

export default function DXYCard({ data }: Props) {
  const history = data.history;
  const max = Math.max(...(history.length ? history : [0]));
  const min = Math.min(...(history.length ? history : [0]));
  const range = max - min || 1;

  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">DXY Dollar Index</h4>
        <MetricBadge
          label={SIGNAL_LABEL[data.signal] ?? data.signal}
          variant={SIGNAL_VARIANT[data.signal] ?? "neutral"}
        />
      </div>
      <div className="macro-card__big-number">
        {data.level !== null ? data.level.toFixed(1) : "—"}
      </div>
      <p className="macro-card__desc">{data.description}</p>

      {history.length > 1 && (
        <svg className="regime-sparkline" viewBox={`0 0 ${history.length} 30`} preserveAspectRatio="none">
          <polyline
            fill="none"
            stroke="var(--accent-blue)"
            strokeWidth="1.5"
            points={history.map((v, i) => `${i},${30 - ((v - min) / range) * 28}`).join(" ")}
          />
        </svg>
      )}

      <div className="macro-card__details">
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">1D</span>
          <span className="macro-card__detail-value">{fmtChange(data.change_1d)}</span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">1W</span>
          <span className="macro-card__detail-value">{fmtChange(data.change_1w)}</span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">1M</span>
          <span className="macro-card__detail-value">{fmtChange(data.change_1m)}</span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">3M</span>
          <span className="macro-card__detail-value">{fmtChange(data.change_3m)}</span>
        </div>
      </div>
    </div>
  );
}
