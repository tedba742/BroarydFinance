import type { LaborData, LaborEntry } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: LaborData;
}

const SIGNAL_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  VERY_TIGHT: "green",
  STRONG: "green",
  LOW: "green",
  NORMAL: "light-green",
  WEAK: "amber",
  RISING: "amber",
  RECESSION: "red",
  UNKNOWN: "neutral",
};

function SignalSection({ label, entry, unit }: { label: string; entry: LaborEntry; unit: string }) {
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
          label={entry.signal.replace("_", " ")}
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
      <span className="regime-signal__context">{entry.description}</span>
    </div>
  );
}

export default function LaborCard({ data }: Props) {
  return (
    <div className="macro-card">
      <h4 className="macro-card__title" style={{ marginBottom: 16 }}>Labor Market</h4>
      <div className="regime-signals">
        <SignalSection label="Unemployment Rate" entry={data.unemployment} unit="%" />
        <SignalSection label="Initial Jobless Claims (4W avg)" entry={data.jobless_claims} unit="K" />
      </div>
    </div>
  );
}
