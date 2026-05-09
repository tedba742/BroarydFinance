import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ReferenceLine, ResponsiveContainer,
} from "recharts";
import type { FinancialConditionsData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: FinancialConditionsData;
}

const SIGNAL_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  VERY_LOOSE: "red",
  LOOSE: "amber",
  TIGHT: "amber",
  VERY_TIGHT: "green",
  UNKNOWN: "neutral",
};

const SIGNAL_LABEL: Record<string, string> = {
  VERY_LOOSE: "Very Loose",
  LOOSE: "Loose",
  TIGHT: "Tight",
  VERY_TIGHT: "Very Tight",
};

const STRESS_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  HIGH_STRESS: "red",
  ABOVE_AVERAGE: "amber",
  BELOW_AVERAGE: "green",
  LOW_STRESS: "green",
};

function fmtChange(v: number | null): JSX.Element {
  if (v === null || v === undefined) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const color = v > 0 ? "var(--red)" : v < 0 ? "var(--green-bright)" : "var(--text-muted)";
  const sign = v > 0 ? "+" : "";
  return <span style={{ color }}>{sign}{v.toFixed(3)}</span>;
}

export default function FinancialConditionsCard({ data }: Props) {
  const { nfci, sub_indices, stlfsi } = data;

  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Financial Conditions</h4>
        <div style={{ display: "flex", gap: 8 }}>
          <MetricBadge
            label={`NFCI: ${SIGNAL_LABEL[nfci.signal] ?? nfci.signal}`}
            variant={SIGNAL_VARIANT[nfci.signal] ?? "neutral"}
          />
          <MetricBadge
            label={`Stress: ${stlfsi.signal.replace("_", " ")}`}
            variant={STRESS_VARIANT[stlfsi.signal] ?? "neutral"}
          />
        </div>
      </div>

      <div className="macro-card__big-number">
        {nfci.value !== null ? nfci.value.toFixed(2) : "—"}
      </div>

      <div className="macro-card__details" style={{ marginBottom: 16 }}>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">1M Change</span>
          <span className="macro-card__detail-value">{fmtChange(nfci.change_1m)}</span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">3M Change</span>
          <span className="macro-card__detail-value">{fmtChange(nfci.change_3m)}</span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">1Y Change</span>
          <span className="macro-card__detail-value">{fmtChange(nfci.change_1y)}</span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">Credit</span>
          <span className="macro-card__detail-value">
            {sub_indices.credit !== null ? sub_indices.credit.toFixed(2) : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">Risk</span>
          <span className="macro-card__detail-value">
            {sub_indices.risk !== null ? sub_indices.risk.toFixed(2) : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">Leverage</span>
          <span className="macro-card__detail-value">
            {sub_indices.leverage !== null ? sub_indices.leverage.toFixed(2) : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">STLFSI</span>
          <span className="macro-card__detail-value">
            {stlfsi.value !== null ? stlfsi.value.toFixed(2) : "—"}
          </span>
        </div>
      </div>

      {/* NFCI History Chart */}
      {nfci.history.length > 0 && (
        <ResponsiveContainer width="100%" height={180}>
          <LineChart data={nfci.history} margin={{ top: 4, right: 8, bottom: 4, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
            <XAxis
              dataKey="date"
              tick={{ fill: "var(--text-muted)", fontSize: 9 }}
              axisLine={{ stroke: "var(--border)" }}
              tickFormatter={(d) => d.slice(5)}
              interval={25}
            />
            <YAxis
              tick={{ fill: "var(--text-muted)", fontSize: 10 }}
              axisLine={{ stroke: "var(--border)" }}
              width={40}
            />
            <Tooltip
              contentStyle={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 6 }}
              labelStyle={{ color: "var(--text-primary)", fontWeight: 600, fontSize: 11 }}
              formatter={(v: number) => [v?.toFixed(3), "NFCI"]}
            />
            <ReferenceLine y={0} stroke="var(--text-muted)" strokeDasharray="4 4" />
            <Line type="monotone" dataKey="value" stroke="#ff9800" strokeWidth={1.5} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      )}

      <p className="macro-card__desc" style={{ marginTop: 8, marginBottom: 0 }}>
        {data.description}
      </p>
    </div>
  );
}
