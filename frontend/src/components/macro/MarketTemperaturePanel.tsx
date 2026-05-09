import type { MarketTemperatureData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: MarketTemperatureData;
}

const TEMP_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  SCORCHING: "red",
  HOT: "red",
  WARM: "amber",
  NEUTRAL: "neutral",
  COOL: "amber",
  COLD: "green",
  FREEZING: "green",
};

const TEMP_EMOJI: Record<string, string> = {
  SCORCHING: "🔥",
  HOT: "🌡️",
  WARM: "☀️",
  NEUTRAL: "⚖️",
  COOL: "🌤️",
  COLD: "❄️",
  FREEZING: "🥶",
};

function ScoreBar({ score, min, max }: { score: number; min: number; max: number }) {
  const range = max - min;
  const pct = ((score - min) / range) * 100;
  // Color: red at +10 (excess), blue at -10 (fear), neutral at 0
  const hue = Math.round(((max - score) / range) * 240); // 0=red, 240=blue
  return (
    <div className="temp-bar">
      <div className="temp-bar__track">
        <div className="temp-bar__labels">
          <span>Fear</span>
          <span>Neutral</span>
          <span>Greed</span>
        </div>
        <div className="temp-bar__rail">
          <div
            className="temp-bar__marker"
            style={{ left: `${pct}%`, background: `hsl(${hue}, 80%, 50%)` }}
          />
        </div>
      </div>
      <div className="temp-bar__score" style={{ color: `hsl(${hue}, 80%, 50%)` }}>
        {score > 0 ? "+" : ""}{score}
      </div>
    </div>
  );
}

export default function MarketTemperaturePanel({ data }: Props) {
  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">
          Market Temperature {TEMP_EMOJI[data.temperature] ?? ""}
        </h4>
        <MetricBadge
          label={data.temperature}
          variant={TEMP_VARIANT[data.temperature] ?? "neutral"}
        />
      </div>

      <ScoreBar score={data.score} min={data.min_score} max={data.max_score} />

      <p className="macro-card__desc">{data.description}</p>

      {/* Component breakdown */}
      <div className="temp-components">
        {data.components.map((c) => (
          <div key={c.name} className="temp-component">
            <div className="temp-component__header">
              <span className="temp-component__name">{c.name}</span>
              <span
                className="temp-component__score"
                style={{
                  color: c.score > 0 ? "var(--red)" : c.score < 0 ? "var(--green-bright)" : "var(--text-muted)",
                }}
              >
                {c.score > 0 ? "+" : ""}{c.score}
              </span>
            </div>
            <span className="temp-component__reason">{c.reason}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
