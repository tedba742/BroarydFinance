import type { SentimentData, SentimentEntry } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: SentimentData;
}

const SIGNAL_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  OPTIMISTIC: "green",
  EXPANDING: "green",
  NEUTRAL: "light-green",
  SLOW: "amber",
  PESSIMISTIC: "amber",
  STALLING: "amber",
  CRISIS: "red",
  CONTRACTING: "red",
  UNKNOWN: "neutral",
};

function SignalSection({ label, entry, unit }: { label: string; entry: SentimentEntry; unit: string }) {
  const history = entry.history;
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
          label={entry.signal}
          variant={SIGNAL_VARIANT[entry.signal] ?? "neutral"}
        />
      </div>
      <div className="regime-signal__value">
        {entry.value !== null ? `${entry.value}${unit}` : "—"}
      </div>
      {values.length > 1 && (
        <svg className="regime-sparkline" viewBox={`0 0 ${w} 30`} preserveAspectRatio="none">
          <polyline
            fill="none"
            stroke="var(--accent-blue)"
            strokeWidth="1.2"
            points={values.map((v, i) => `${i},${30 - ((v - min) / range) * 28}`).join(" ")}
          />
        </svg>
      )}
      {entry.yoy_pct !== null && (
        <div className="regime-signal__sub">
          <span>YoY: <span style={{
            color: entry.yoy_pct >= 0 ? "var(--green-bright)" : "var(--red)"
          }}>{entry.yoy_pct > 0 ? "+" : ""}{entry.yoy_pct}%</span></span>
        </div>
      )}
      <span className="regime-signal__context">{entry.description}</span>
    </div>
  );
}

export default function SentimentCard({ data }: Props) {
  return (
    <div className="macro-card">
      <h4 className="macro-card__title" style={{ marginBottom: 16 }}>Economic Sentiment</h4>
      <div className="regime-signals">
        <SignalSection label="Consumer Sentiment (UMich)" entry={data.consumer_sentiment} unit="" />
        <SignalSection label="Industrial Production" entry={data.industrial_production} unit="" />
      </div>
    </div>
  );
}
