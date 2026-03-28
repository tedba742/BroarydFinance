import type { CreditHealthData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: CreditHealthData;
}

const SIGNAL_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  LOW: "green",
  NORMAL: "light-green",
  DELEVERAGING: "light-green",
  ELEVATED: "amber",
  LEVERAGING: "red",
  STRESSED: "red",
  UNKNOWN: "neutral",
};

function fmtPct(v: number | null): JSX.Element {
  if (v === null) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const color = v > 0 ? "var(--red)" : v < 0 ? "var(--green-bright)" : "var(--text-muted)";
  const sign = v > 0 ? "+" : "";
  return <span style={{ color }}>{sign}{v}%</span>;
}

function fmtAbsChange(v: number | null, unit: string): JSX.Element {
  if (v === null) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const color = v > 0 ? "var(--red)" : v < 0 ? "var(--green-bright)" : "var(--text-muted)";
  const sign = v > 0 ? "+" : "";
  return <span style={{ color }}>{sign}{v.toFixed(2)}{unit}</span>;
}

function Sparkline({ values, color }: { values: number[]; color: string }) {
  if (values.length < 2) return null;
  const max = Math.max(...values);
  const min = Math.min(...values);
  const range = max - min || 1;
  const w = values.length;
  return (
    <svg className="cb-chart" viewBox={`0 0 ${w} 50`} preserveAspectRatio="none">
      <polyline
        fill="none"
        stroke={color}
        strokeWidth="1.2"
        points={values.map((v, i) => `${i},${50 - ((v - min) / range) * 46}`).join(" ")}
      />
    </svg>
  );
}

export default function CreditHealthCard({ data }: Props) {
  const corp = data.corporate_debt;
  const hh = data.household_debt;

  return (
    <div className="macro-card">
      <h4 className="macro-card__title" style={{ marginBottom: 16 }}>Credit Health</h4>

      <div className="cb-grid">
        {/* Corporate Debt */}
        <div className="cb-section">
          <div className="cb-section__header">
            <span className="cb-section__label">Corporate Debt</span>
            <MetricBadge label={corp.signal} variant={SIGNAL_VARIANT[corp.signal] ?? "neutral"} />
          </div>
          <span className="cb-section__value">
            {corp.level_t !== null ? `$${corp.level_t}T` : "—"}
          </span>

          <Sparkline values={corp.history.map((h) => h.value)} color="var(--amber)" />

          <div className="cb-section__stats">
            <div className="cb-section__stat">
              <span className="cb-section__stat-label">QoQ</span>
              <span className="cb-section__stat-value">{fmtPct(corp.qoq_pct)}</span>
            </div>
            <div className="cb-section__stat">
              <span className="cb-section__stat-label">1Y</span>
              <span className="cb-section__stat-value">{fmtPct(corp.yoy_pct)}</span>
            </div>
            <div className="cb-section__stat">
              <span className="cb-section__stat-label">3Y</span>
              <span className="cb-section__stat-value">{fmtPct(corp.change_3y_pct)}</span>
            </div>
            <div className="cb-section__stat">
              <span className="cb-section__stat-label">5Y</span>
              <span className="cb-section__stat-value">{fmtPct(corp.change_5y_pct)}</span>
            </div>
          </div>
          <span className="regime-signal__context">{corp.description}</span>
        </div>

        {/* Household Debt Service */}
        <div className="cb-section">
          <div className="cb-section__header">
            <span className="cb-section__label">Household Debt Service</span>
            <MetricBadge label={hh.signal} variant={SIGNAL_VARIANT[hh.signal] ?? "neutral"} />
          </div>
          <span className="cb-section__value">
            {hh.value !== null ? `${hh.value}%` : "—"}
          </span>

          <Sparkline values={hh.history.map((h) => h.value)} color="var(--red)" />

          <div className="cb-section__stats">
            <div className="cb-section__stat">
              <span className="cb-section__stat-label">QoQ</span>
              <span className="cb-section__stat-value">{fmtAbsChange(hh.qoq_change, "pp")}</span>
            </div>
            <div className="cb-section__stat">
              <span className="cb-section__stat-label">1Y</span>
              <span className="cb-section__stat-value">{fmtAbsChange(hh.yoy_change, "pp")}</span>
            </div>
            <div className="cb-section__stat">
              <span className="cb-section__stat-label">3Y</span>
              <span className="cb-section__stat-value">{fmtAbsChange(hh.change_3y, "pp")}</span>
            </div>
            <div className="cb-section__stat">
              <span className="cb-section__stat-label">5Y</span>
              <span className="cb-section__stat-value">{fmtAbsChange(hh.change_5y, "pp")}</span>
            </div>
          </div>
          <div className="cb-section__stats" style={{ marginTop: 4 }}>
            <div className="cb-section__stat">
              <span className="cb-section__stat-label">Peak</span>
              <span className="cb-section__stat-value">{hh.peak}%</span>
            </div>
            <div className="cb-section__stat">
              <span className="cb-section__stat-label">Trough</span>
              <span className="cb-section__stat-value">{hh.trough}%</span>
            </div>
          </div>
          <span className="regime-signal__context">{hh.description}</span>
        </div>
      </div>
    </div>
  );
}
