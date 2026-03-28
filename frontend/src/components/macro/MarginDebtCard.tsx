import type { MarginDebtData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: MarginDebtData;
}

const SIGNAL_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  NORMAL: "green",
  ELEVATED: "amber",
  EUPHORIA: "red",
  DELEVERAGING: "red",
  UNKNOWN: "neutral",
};

const SIGNAL_LABEL: Record<string, string> = {
  NORMAL: "Normal Growth",
  ELEVATED: "Elevated Growth",
  EUPHORIA: "Euphoria",
  DELEVERAGING: "Deleveraging",
  UNKNOWN: "No Data",
};

export default function MarginDebtCard({ data }: Props) {
  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Margin Debt</h4>
        <MetricBadge
          label={SIGNAL_LABEL[data.signal] ?? data.signal}
          variant={SIGNAL_VARIANT[data.signal] ?? "neutral"}
        />
      </div>
      <div className="macro-card__big-number">
        {data.level_bn !== null ? `$${data.level_bn}B` : "—"}
      </div>
      <p className="macro-card__desc">{data.description}</p>
      <div className="macro-card__details">
        {data.yoy_change_pct !== null && (
          <div className="macro-card__detail">
            <span className="macro-card__detail-label">YoY Change</span>
            <span className="macro-card__detail-value" style={{
              color: data.yoy_change_pct >= 0 ? "var(--green-bright)" : "var(--red)"
            }}>
              {data.yoy_change_pct > 0 ? "+" : ""}{data.yoy_change_pct}%
            </span>
          </div>
        )}
        {data.qoq_change_pct !== null && (
          <div className="macro-card__detail">
            <span className="macro-card__detail-label">QoQ Change</span>
            <span className="macro-card__detail-value" style={{
              color: data.qoq_change_pct >= 0 ? "var(--green-bright)" : "var(--red)"
            }}>
              {data.qoq_change_pct > 0 ? "+" : ""}{data.qoq_change_pct}%
            </span>
          </div>
        )}
        {data.latest_date && (
          <div className="macro-card__detail">
            <span className="macro-card__detail-label">As Of</span>
            <span className="macro-card__detail-value">{data.latest_date}</span>
          </div>
        )}
      </div>
    </div>
  );
}
