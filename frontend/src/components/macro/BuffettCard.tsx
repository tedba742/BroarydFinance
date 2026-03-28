import type { BuffettData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: BuffettData;
}

const SIGNAL_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  STRONGLY_UNDERVALUED: "green",
  UNDERVALUED: "light-green",
  FAIR: "amber",
  OVERVALUED: "red",
  STRONGLY_OVERVALUED: "red",
  UNKNOWN: "neutral",
};

const SIGNAL_LABEL: Record<string, string> = {
  STRONGLY_UNDERVALUED: "Strongly Undervalued",
  UNDERVALUED: "Undervalued",
  FAIR: "Fairly Valued",
  OVERVALUED: "Overvalued",
  STRONGLY_OVERVALUED: "Strongly Overvalued",
  UNKNOWN: "No Data",
};

export default function BuffettCard({ data }: Props) {
  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Buffett Indicator</h4>
        <MetricBadge
          label={SIGNAL_LABEL[data.signal] ?? data.signal}
          variant={SIGNAL_VARIANT[data.signal] ?? "neutral"}
        />
      </div>
      <div className="macro-card__big-number">
        {data.ratio !== null ? `${data.ratio}%` : "—"}
      </div>
      <p className="macro-card__desc">{data.description}</p>
      <div className="macro-card__details">
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">US Market Cap</span>
          <span className="macro-card__detail-value">
            {data.market_cap_t !== null ? `$${data.market_cap_t}T` : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">US GDP</span>
          <span className="macro-card__detail-value">
            {data.gdp_t !== null ? `$${data.gdp_t}T` : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">Wilshire 5000</span>
          <span className="macro-card__detail-value">
            {data.wilshire_level !== null
              ? data.wilshire_level.toLocaleString("en-US", { maximumFractionDigits: 0 })
              : "—"}
          </span>
        </div>
      </div>
    </div>
  );
}
