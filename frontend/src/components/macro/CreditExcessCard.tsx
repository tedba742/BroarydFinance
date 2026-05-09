import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer,
} from "recharts";
import type { CreditExcessData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: CreditExcessData;
}

const SIGNAL_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  EXTREME_GREED: "red",
  GREEDY: "red",
  NEUTRAL: "neutral",
  CAUTIOUS: "amber",
  FEARFUL: "green",
};

const SIGNAL_LABEL: Record<string, string> = {
  EXTREME_GREED: "Extreme Greed",
  GREEDY: "Greedy",
  NEUTRAL: "Neutral",
  CAUTIOUS: "Cautious",
  FEARFUL: "Fearful",
};

export default function CreditExcessCard({ data }: Props) {
  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Credit Excess (Marks)</h4>
        <MetricBadge
          label={SIGNAL_LABEL[data.signal] ?? data.signal}
          variant={SIGNAL_VARIANT[data.signal] ?? "neutral"}
        />
      </div>

      {/* Spread ladder */}
      <div className="macro-card__details" style={{ marginBottom: 16 }}>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">CCC Spread</span>
          <span className="macro-card__detail-value">
            {data.ccc_spread !== null ? `${data.ccc_spread.toFixed(0)} bp` : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">B Spread</span>
          <span className="macro-card__detail-value">
            {data.b_spread !== null ? `${data.b_spread.toFixed(0)} bp` : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">BB Spread</span>
          <span className="macro-card__detail-value">
            {data.bb_spread !== null ? `${data.bb_spread.toFixed(0)} bp` : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">HY Total</span>
          <span className="macro-card__detail-value">
            {data.hy_total_spread !== null ? `${data.hy_total_spread.toFixed(0)} bp` : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">CCC-BB Diff</span>
          <span className="macro-card__detail-value" style={{
            color: data.ccc_bb_differential !== null
              ? data.percentile !== null && data.percentile < 30 ? "var(--red)" : "var(--text-primary)"
              : "var(--text-muted)",
          }}>
            {data.ccc_bb_differential !== null ? `${data.ccc_bb_differential.toFixed(0)} bp` : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">5Y Percentile</span>
          <span className="macro-card__detail-value">
            {data.percentile !== null ? `${data.percentile}%` : "—"}
          </span>
        </div>
      </div>

      {/* CCC-BB differential history */}
      {data.diff_history.length > 0 && (
        <>
          <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 4, fontWeight: 600 }}>
            CCC-BB Differential (reach for yield)
          </div>
          <ResponsiveContainer width="100%" height={160}>
            <LineChart data={data.diff_history} margin={{ top: 4, right: 8, bottom: 4, left: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis
                dataKey="date"
                tick={{ fill: "var(--text-muted)", fontSize: 9 }}
                axisLine={{ stroke: "var(--border)" }}
                tickFormatter={(d) => d.slice(2, 7)}
                interval={50}
              />
              <YAxis
                tick={{ fill: "var(--text-muted)", fontSize: 10 }}
                axisLine={{ stroke: "var(--border)" }}
                width={40}
                tickFormatter={(v) => `${v}`}
              />
              <Tooltip
                contentStyle={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 6 }}
                labelStyle={{ color: "var(--text-primary)", fontWeight: 600, fontSize: 11 }}
                formatter={(v: number) => [`${v?.toFixed(0)} bp`, "CCC-BB"]}
              />
              <Line type="monotone" dataKey="value" stroke="#f44336" strokeWidth={1.5} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </>
      )}

      {/* CCC spread history */}
      {data.ccc_history.length > 0 && (
        <>
          <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 4, marginTop: 12, fontWeight: 600 }}>
            CCC Spread (absolute level)
          </div>
          <ResponsiveContainer width="100%" height={140}>
            <LineChart data={data.ccc_history} margin={{ top: 4, right: 8, bottom: 4, left: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis
                dataKey="date"
                tick={{ fill: "var(--text-muted)", fontSize: 9 }}
                axisLine={{ stroke: "var(--border)" }}
                tickFormatter={(d) => d.slice(2, 7)}
                interval={50}
              />
              <YAxis
                tick={{ fill: "var(--text-muted)", fontSize: 10 }}
                axisLine={{ stroke: "var(--border)" }}
                width={45}
                tickFormatter={(v) => `${v}`}
              />
              <Tooltip
                contentStyle={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 6 }}
                labelStyle={{ color: "var(--text-primary)", fontWeight: 600, fontSize: 11 }}
                formatter={(v: number) => [`${v?.toFixed(0)} bp`, "CCC"]}
              />
              <Line type="monotone" dataKey="value" stroke="#ff9800" strokeWidth={1.5} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </>
      )}

      <p className="macro-card__desc" style={{ marginTop: 8, marginBottom: 0 }}>
        {data.description}
      </p>
    </div>
  );
}
