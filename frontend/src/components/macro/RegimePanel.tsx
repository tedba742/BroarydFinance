import type { RegimeData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: RegimeData;
}

const REGIME_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  RISK_ON: "green",
  CAUTION: "amber",
  RISK_OFF: "red",
  MIXED: "neutral",
};

const REGIME_LABEL: Record<string, string> = {
  RISK_ON: "Risk On",
  CAUTION: "Caution",
  RISK_OFF: "Risk Off",
  MIXED: "Mixed Signals",
};

const SIGNAL_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  CALM: "green",
  NORMAL: "green",
  ELEVATED: "amber",
  FLAT: "amber",
  FEAR: "red",
  STRESS: "red",
  INVERTED: "red",
  UNKNOWN: "neutral",
};

export default function RegimePanel({ data }: Props) {
  // Mini VIX sparkline
  const vixMax = Math.max(...(data.vix_history.length ? data.vix_history : [0]));
  const vixMin = Math.min(...(data.vix_history.length ? data.vix_history : [0]));
  const vixRange = vixMax - vixMin || 1;

  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Macro Regime</h4>
        <MetricBadge
          label={REGIME_LABEL[data.regime] ?? data.regime}
          variant={REGIME_VARIANT[data.regime] ?? "neutral"}
        />
      </div>
      <p className="macro-card__desc">{data.regime_description}</p>

      <div className="regime-signals">
        <div className="regime-signal">
          <div className="regime-signal__header">
            <span className="regime-signal__name">VIX (Fear Index)</span>
            <MetricBadge
              label={data.vix_signal}
              variant={SIGNAL_VARIANT[data.vix_signal] ?? "neutral"}
            />
          </div>
          <div className="regime-signal__value">
            {data.vix !== null ? data.vix.toFixed(1) : "—"}
          </div>
          {data.vix_history.length > 0 && (
            <svg className="regime-sparkline" viewBox={`0 0 ${data.vix_history.length} 30`} preserveAspectRatio="none">
              <polyline
                fill="none"
                stroke={data.vix_signal === "FEAR" ? "var(--red)" : data.vix_signal === "ELEVATED" ? "var(--amber)" : "var(--green-bright)"}
                strokeWidth="1.5"
                points={data.vix_history.map((v, i) => `${i},${30 - ((v - vixMin) / vixRange) * 28}`).join(" ")}
              />
            </svg>
          )}
          <span className="regime-signal__context">
            {"< 20 calm | 20-30 elevated | > 30 fear"}
          </span>
        </div>

        <div className="regime-signal">
          <div className="regime-signal__header">
            <span className="regime-signal__name">HY Credit Spread</span>
            <MetricBadge
              label={data.hy_signal}
              variant={SIGNAL_VARIANT[data.hy_signal] ?? "neutral"}
            />
          </div>
          <div className="regime-signal__value">
            {data.hy_spread !== null ? `${data.hy_spread.toFixed(2)}%` : "—"}
          </div>
          <span className="regime-signal__context">
            {"< 4% normal | 4-5% elevated | > 5% stress"}
          </span>
        </div>

        <div className="regime-signal">
          <div className="regime-signal__header">
            <span className="regime-signal__name">Yield Curve (2Y/10Y)</span>
            <MetricBadge
              label={data.yield_spread_signal}
              variant={SIGNAL_VARIANT[data.yield_spread_signal] ?? "neutral"}
            />
          </div>
          <div className="regime-signal__value">
            {data.yield_spread !== null
              ? `${data.yield_spread > 0 ? "+" : ""}${data.yield_spread.toFixed(2)}%`
              : "—"}
          </div>
          <div className="regime-signal__sub">
            {data.us_2y !== null && <span>2Y: {data.us_2y}%</span>}
            {data.us_10y !== null && <span>10Y: {data.us_10y}%</span>}
          </div>
          <span className="regime-signal__context">
            {"Negative = inverted (recession signal)"}
          </span>
        </div>
      </div>
    </div>
  );
}
