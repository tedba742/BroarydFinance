import type { EUSentimentData, CLIEntry } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: EUSentimentData;
}

const TREND_V: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  EXPANDING: "green",
  STABLE: "light-green",
  SLOWING: "amber",
  CONTRACTING: "red",
  UNKNOWN: "neutral",
};

const AGG_V: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  SYNCHRONIZED_EXPANSION: "green",
  DIVERGING: "amber",
  SYNCHRONIZED_SLOWING: "amber",
  SYNCHRONIZED_CONTRACTION: "red",
};

const FLAG: Record<string, string> = {
  US: "\u{1F1FA}\u{1F1F8}", DE: "\u{1F1E9}\u{1F1EA}", FR: "\u{1F1EB}\u{1F1F7}",
  UK: "\u{1F1EC}\u{1F1E7}", JP: "\u{1F1EF}\u{1F1F5}", CA: "\u{1F1E8}\u{1F1E6}",
  IT: "\u{1F1EE}\u{1F1F9}", ES: "\u{1F1EA}\u{1F1F8}", G7: "\u{1F30D}",
};

const COUNTRY_NAME: Record<string, string> = {
  US: "United States", DE: "Germany", FR: "France",
  UK: "United Kingdom", JP: "Japan", CA: "Canada",
  IT: "Italy", ES: "Spain", G7: "G7 Aggregate",
};

function MiniChart({ history, color }: { history: { date: string; value: number }[]; color: string }) {
  if (!history || history.length < 2) return null;
  const vals = history.map((h) => h.value);
  const max = Math.max(...vals);
  const min = Math.min(...vals);
  const range = max - min || 1;
  const w = vals.length;
  return (
    <svg viewBox={`0 0 ${w} 36`} preserveAspectRatio="none" style={{ height: 28, width: "100%" }}>
      <line x1="0" y1={36 - ((100 - min) / range) * 32} x2={w} y2={36 - ((100 - min) / range) * 32}
        stroke="var(--text-muted)" strokeWidth="0.5" strokeDasharray="3 3" />
      <polyline fill="none" stroke={color} strokeWidth="1.2"
        points={vals.map((v, i) => `${i},${36 - ((v - min) / range) * 32}`).join(" ")} />
    </svg>
  );
}

function CLIRow({ code, entry }: { code: string; entry: CLIEntry }) {
  if (entry.cli === null && entry.cli_prev === null && (!entry.history || entry.history.length === 0)) {
    return null; // Skip entirely if no data
  }

  const delta = entry.cli !== null && entry.cli_prev !== null
    ? (entry.cli - entry.cli_prev).toFixed(2)
    : null;
  const deltaColor = delta !== null
    ? parseFloat(delta) >= 0 ? "var(--green-bright)" : "var(--red)"
    : "var(--text-muted)";

  return (
    <div className="regime-signal">
      <div className="regime-signal__header">
        <span className="regime-signal__name">
          {FLAG[code] ?? ""} {COUNTRY_NAME[code] ?? code}
        </span>
        <MetricBadge label={(entry.trend ?? "UNKNOWN").replace(/_/g, " ")} variant={TREND_V[entry.trend] ?? "neutral"} />
      </div>
      <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
        <span style={{ fontSize: 22, fontWeight: 700, fontVariantNumeric: "tabular-nums" }}>
          {entry.cli !== null ? entry.cli.toFixed(1) : "—"}
        </span>
        {delta !== null && (
          <span style={{ fontSize: 12, color: deltaColor }}>
            {parseFloat(delta) >= 0 ? "+" : ""}{delta}
          </span>
        )}
      </div>
      <MiniChart history={entry.history} color={entry.trend === "EXPANDING" ? "#059669" : entry.trend === "CONTRACTING" ? "#dc2626" : "#d97706"} />
    </div>
  );
}

// Order: G7 first, then US, then major EU, then rest
const ORDER = ["G7", "US", "DE", "FR", "UK", "IT", "ES", "JP", "CA"];

export default function EUSentimentPanel({ data }: Props) {
  const sorted = ORDER.filter((c) => data.indicators[c]);

  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Global Leading Indicators (OECD CLI)</h4>
        <MetricBadge
          label={(data.aggregate_signal ?? "UNKNOWN").replace(/_/g, " ")}
          variant={AGG_V[data.aggregate_signal] ?? "neutral"}
        />
      </div>

      <p className="macro-card__desc">{data.description}</p>
      <p style={{ fontSize: 10, color: "var(--text-muted)", margin: "0 0 12px" }}>
        CLI = 100 baseline. Above 100 = above trend (expansion). Below 100 = below trend (contraction). Dashed line = 100.
      </p>

      {/* ZEW Eurozone Sentiment */}
      {data.zew_eurozone && data.zew_eurozone.value !== null && data.zew_eurozone.value !== undefined && (
        <div className="regime-signal" style={{ marginBottom: 12 }}>
          <div className="regime-signal__header">
            <span className="regime-signal__name">{FLAG.DE} ZEW Eurozone Expectations</span>
            <MetricBadge label={(data.zew_eurozone.signal ?? "UNKNOWN").replace(/_/g, " ")} variant={TREND_V[data.zew_eurozone.signal] ?? "neutral"} />
          </div>
          <div style={{ fontSize: 22, fontWeight: 700, fontVariantNumeric: "tabular-nums" }}>
            {data.zew_eurozone.value.toFixed(1)}
          </div>
          <MiniChart history={data.zew_eurozone.history} color="var(--accent-blue)" />
        </div>
      )}

      {/* Country CLI indicators */}
      <div className="regime-signals">
        {sorted.map((code) => (
          <CLIRow key={code} code={code} entry={data.indicators[code]} />
        ))}
      </div>
    </div>
  );
}
