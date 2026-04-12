import type { RecessionWatchData, RecessionIndicator } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: RecessionWatchData;
}

const SIGNAL_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  LOW: "green",
  WATCH: "light-green",
  ELEVATED: "amber",
  HIGH_RISK: "red",
  // Sub-indicator signals
  CLEAR: "green",
  NORMAL: "green",
  ANCHORED: "green",
  EASING: "green",
  STEEP: "green",
  POSITIVE: "light-green",
  NEUTRAL: "light-green",
  FLAT: "amber",
  WARNING: "amber",
  MILD_TIGHTENING: "amber",
  RISING: "amber",
  ELEVATED_: "amber",
  LOW_: "amber",
  DEPRESSED: "amber",
  TIGHTENING: "red",
  INVERTED: "red",
  SEVERE_TIGHTENING: "red",
  TRIGGERED: "red",
  RECESSION: "red",
  DEEPLY_INVERTED: "red",
  STRESS: "red",
  PEAK: "red",
  DEANCHORING: "red",
  HIGH: "red",
  NEGATIVE: "red",
  UNKNOWN: "neutral",
};

function badgeVariant(signal: string): "green" | "light-green" | "amber" | "red" | "neutral" {
  return SIGNAL_VARIANT[signal] ?? "neutral";
}

function MiniChart({ history, color, threshold }: {
  history?: { date: string; value: number }[];
  color: string;
  threshold?: number;
}) {
  if (!history || history.length < 2) return null;
  const values = history.map((h) => h.value);
  const allVals = threshold !== undefined ? [...values, threshold] : values;
  const max = Math.max(...allVals);
  const min = Math.min(...allVals);
  const range = max - min || 1;
  const w = values.length;

  return (
    <svg className="cb-chart" viewBox={`0 0 ${w} 50`} preserveAspectRatio="none" style={{ height: 40 }}>
      <defs>
        <linearGradient id={`grad-rw-${color.replace(/[^a-z]/g, "")}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.2" />
          <stop offset="100%" stopColor={color} stopOpacity="0.02" />
        </linearGradient>
      </defs>
      <polygon
        fill={`url(#grad-rw-${color.replace(/[^a-z]/g, "")})`}
        points={`0,50 ${values.map((v, i) => `${i},${50 - ((v - min) / range) * 46}`).join(" ")} ${w - 1},50`}
      />
      <polyline
        fill="none"
        stroke={color}
        strokeWidth="1.2"
        points={values.map((v, i) => `${i},${50 - ((v - min) / range) * 46}`).join(" ")}
      />
      {threshold !== undefined && (
        <line
          x1="0" y1={50 - ((threshold - min) / range) * 46}
          x2={w} y2={50 - ((threshold - min) / range) * 46}
          stroke="var(--red)" strokeWidth="0.8" strokeDasharray="4 3"
        />
      )}
    </svg>
  );
}

function IndicatorRow({ indicator, chartColor, chartKey }: {
  indicator: RecessionIndicator;
  chartColor: string;
  chartKey?: "history" | "ci_history" | "cc_history" | "mtg_history";
}) {
  const history = chartKey ? indicator[chartKey] : indicator.history;

  return (
    <div className="regime-signal">
      <div className="regime-signal__header">
        <span className="regime-signal__name">{indicator.name}</span>
        <MetricBadge label={indicator.signal.replace(/_/g, " ")} variant={badgeVariant(indicator.signal)} />
      </div>
      {indicator.value !== undefined && indicator.value !== null && (
        <div className="regime-signal__value">
          {typeof indicator.value === "number" ? indicator.value.toFixed(2) : indicator.value}
          {indicator.threshold !== undefined && (
            <span style={{ fontSize: 12, color: "var(--text-muted)", marginLeft: 8 }}>
              trigger: {indicator.threshold}
            </span>
          )}
        </div>
      )}
      {/* Show lending values */}
      {indicator.ci_tightening !== undefined && indicator.ci_tightening !== null && (
        <div className="regime-signal__value" style={{ fontSize: 20 }}>
          C&I: {indicator.ci_tightening.toFixed(1)}%
          {indicator.cc_tightening !== null && indicator.cc_tightening !== undefined && (
            <span style={{ marginLeft: 16 }}>CC: {indicator.cc_tightening.toFixed(1)}%</span>
          )}
        </div>
      )}
      {/* Show delinquency values */}
      {indicator.cc_delinquency !== undefined && indicator.cc_delinquency !== null && (
        <div className="regime-signal__value" style={{ fontSize: 20 }}>
          CC: {indicator.cc_delinquency.toFixed(2)}%
          {indicator.mtg_delinquency !== null && indicator.mtg_delinquency !== undefined && (
            <span style={{ marginLeft: 16 }}>Mtg: {indicator.mtg_delinquency.toFixed(2)}%</span>
          )}
        </div>
      )}
      <p style={{ fontSize: 11, color: "var(--text-muted)", margin: "6px 0 0", lineHeight: 1.4 }}>
        {indicator.description}
      </p>
      {indicator.change_1m !== undefined && indicator.change_1m !== null && (
        <div className="regime-signal__sub">
          <span>1M: <span style={{ color: indicator.change_1m > 0 ? "var(--green-bright)" : "var(--red)" }}>
            {indicator.change_1m > 0 ? "+" : ""}{indicator.change_1m.toFixed(3)}
          </span></span>
          {indicator.change_3m !== undefined && indicator.change_3m !== null && (
            <span>3M: <span style={{ color: indicator.change_3m > 0 ? "var(--green-bright)" : "var(--red)" }}>
              {indicator.change_3m > 0 ? "+" : ""}{indicator.change_3m.toFixed(3)}
            </span></span>
          )}
        </div>
      )}
      <MiniChart
        history={history as { date: string; value: number }[] | undefined}
        color={chartColor}
        threshold={indicator.threshold}
      />
    </div>
  );
}

const SCORE_COLOR = (score: number) =>
  score >= 6 ? "var(--red)" :
  score >= 3 ? "var(--amber)" :
  "var(--green-bright)";

export default function RecessionWatchCard({ data }: Props) {
  const { indicators: ind } = data;

  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Recession Watch</h4>
        <MetricBadge
          label={data.signal.replace(/_/g, " ")}
          variant={badgeVariant(data.signal)}
        />
      </div>

      {/* Score gauge */}
      <div style={{ display: "flex", alignItems: "baseline", gap: 8, marginBottom: 4 }}>
        <span style={{ fontSize: 48, fontWeight: 800, color: SCORE_COLOR(data.score), fontVariantNumeric: "tabular-nums" }}>
          {data.score}
        </span>
        <span style={{ fontSize: 20, color: "var(--text-muted)" }}>/10</span>
      </div>
      <p className="macro-card__desc">{data.description}</p>

      {/* Score bar */}
      <div style={{
        height: 6, borderRadius: 3, background: "var(--surface-2)",
        marginBottom: 20, overflow: "hidden",
      }}>
        <div style={{
          height: "100%", borderRadius: 3, width: `${data.score * 10}%`,
          background: SCORE_COLOR(data.score),
          transition: "width 0.3s",
        }} />
      </div>

      <div className="regime-signals">
        <IndicatorRow indicator={ind.sahm} chartColor="var(--red)" />
        <IndicatorRow indicator={ind.yield_curve_10y3m} chartColor="var(--accent-blue)" />
        <IndicatorRow indicator={ind.lei} chartColor="var(--amber)" />
        <IndicatorRow indicator={ind.temp_employment} chartColor="var(--accent-blue)" />
        <IndicatorRow indicator={ind.quit_rate} chartColor="var(--green-bright)" />
        <IndicatorRow indicator={ind.continuing_claims} chartColor="var(--red)" />
        <IndicatorRow indicator={ind.bank_lending} chartColor="var(--amber)" chartKey="ci_history" />
        <IndicatorRow indicator={ind.delinquencies} chartColor="var(--red)" chartKey="cc_history" />
        <IndicatorRow indicator={ind.inventory_sales} chartColor="var(--amber)" />
        <IndicatorRow indicator={ind.profit_margins} chartColor="var(--green-bright)" />
        <IndicatorRow indicator={ind.forward_inflation} chartColor="var(--amber)" />
        <IndicatorRow indicator={ind.term_premium} chartColor="var(--accent-blue)" />
      </div>
    </div>
  );
}
