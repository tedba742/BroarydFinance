import type { FedFundsData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: FedFundsData;
}

const TREND_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  CUTTING: "green",
  HOLD: "amber",
  HIKING: "red",
  UNKNOWN: "neutral",
};

const TREND_LABEL: Record<string, string> = {
  CUTTING: "Cutting",
  HOLD: "Holding",
  HIKING: "Hiking",
  UNKNOWN: "Unknown",
};

export default function FedFundsCard({ data }: Props) {
  const history = data.history;
  const max = Math.max(...(history.length ? history : [0]));
  const min = Math.min(...(history.length ? history : [0]));
  const range = max - min || 1;

  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Fed Funds Rate</h4>
        <MetricBadge
          label={TREND_LABEL[data.trend] ?? data.trend}
          variant={TREND_VARIANT[data.trend] ?? "neutral"}
        />
      </div>
      <div className="macro-card__big-number">
        {data.rate !== null ? `${data.rate}%` : "—"}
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
    </div>
  );
}
