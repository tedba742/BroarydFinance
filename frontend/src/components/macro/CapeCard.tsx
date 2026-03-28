import type { CapeData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: CapeData;
}

const SIGNAL_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  CHEAP: "green",
  FAIR: "light-green",
  EXPENSIVE: "amber",
  BUBBLE: "red",
  UNKNOWN: "neutral",
};

const SIGNAL_LABEL: Record<string, string> = {
  CHEAP: "Cheap",
  FAIR: "Fair Value",
  EXPENSIVE: "Expensive",
  BUBBLE: "Bubble Territory",
  UNKNOWN: "No Data",
};

export default function CapeCard({ data }: Props) {
  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Shiller CAPE Ratio</h4>
        <MetricBadge
          label={SIGNAL_LABEL[data.signal] ?? data.signal}
          variant={SIGNAL_VARIANT[data.signal] ?? "neutral"}
        />
      </div>
      <div className="macro-card__big-number">
        {data.ratio !== null ? `${data.ratio}x` : "—"}
      </div>
      <p className="macro-card__desc">{data.description}</p>
      <div className="macro-card__details">
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">Historical Mean</span>
          <span className="macro-card__detail-value">{data.mean}x</span>
        </div>
        {data.ratio !== null && (
          <div className="macro-card__detail">
            <span className="macro-card__detail-label">vs Mean</span>
            <span className="macro-card__detail-value" style={{
              color: data.ratio > data.mean ? "var(--red)" : "var(--green-bright)"
            }}>
              {data.ratio > data.mean ? "+" : ""}{((data.ratio / data.mean - 1) * 100).toFixed(0)}%
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
