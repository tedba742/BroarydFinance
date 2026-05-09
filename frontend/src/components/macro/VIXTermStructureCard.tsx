import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer,
} from "recharts";
import type { VIXTermStructureData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: VIXTermStructureData;
}

const STRUCT_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  CONTANGO: "amber",
  BACKWARDATION: "red",
  FLAT: "neutral",
};

const STRUCT_LABEL: Record<string, string> = {
  CONTANGO: "Contango (Complacent)",
  BACKWARDATION: "Backwardation (Fear)",
  FLAT: "Flat",
};

export default function VIXTermStructureCard({ data }: Props) {
  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">VIX Term Structure</h4>
        <MetricBadge
          label={STRUCT_LABEL[data.structure] ?? data.structure}
          variant={STRUCT_VARIANT[data.structure] ?? "neutral"}
        />
      </div>

      <div className="macro-card__big-number">
        {data.spot !== null ? data.spot.toFixed(1) : "—"}
        <span style={{ fontSize: 14, fontWeight: 400, color: "var(--text-muted)", marginLeft: 6 }}>
          VIX
        </span>
      </div>

      <div className="macro-card__details" style={{ marginBottom: 16 }}>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">9-Day</span>
          <span className="macro-card__detail-value">
            {data.vix_9d !== null ? data.vix_9d.toFixed(1) : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">3-Month</span>
          <span className="macro-card__detail-value">
            {data.vix_3m !== null ? data.vix_3m.toFixed(1) : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">6-Month</span>
          <span className="macro-card__detail-value">
            {data.vix_6m !== null ? data.vix_6m.toFixed(1) : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">1-Year</span>
          <span className="macro-card__detail-value">
            {data.vix_1y !== null ? data.vix_1y.toFixed(1) : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">Spot/3M Ratio</span>
          <span className="macro-card__detail-value" style={{
            color: data.ratio_spot_3m !== null
              ? data.ratio_spot_3m > 1 ? "var(--red)" : "var(--text-primary)"
              : "var(--text-muted)",
          }}>
            {data.ratio_spot_3m !== null ? data.ratio_spot_3m.toFixed(3) : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">6M Percentile</span>
          <span className="macro-card__detail-value">
            {data.percentile !== null ? `${data.percentile}%` : "—"}
          </span>
        </div>
      </div>

      {/* Term structure curve */}
      {data.curve.length > 0 && (
        <ResponsiveContainer width="100%" height={180}>
          <LineChart data={data.curve} margin={{ top: 4, right: 8, bottom: 4, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
            <XAxis
              dataKey="tenor"
              tick={{ fill: "var(--text-muted)", fontSize: 11 }}
              axisLine={{ stroke: "var(--border)" }}
            />
            <YAxis
              tick={{ fill: "var(--text-muted)", fontSize: 11 }}
              axisLine={{ stroke: "var(--border)" }}
              width={40}
            />
            <Tooltip
              contentStyle={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 6 }}
              labelStyle={{ color: "var(--text-primary)", fontWeight: 600 }}
              formatter={(v: number) => [v?.toFixed(2), "VIX"]}
            />
            <Line
              type="monotone"
              dataKey="value"
              stroke={data.structure === "BACKWARDATION" ? "#f44336" : "#388bfd"}
              strokeWidth={2}
              dot={{ r: 4, fill: data.structure === "BACKWARDATION" ? "#f44336" : "#388bfd" }}
              connectNulls
            />
          </LineChart>
        </ResponsiveContainer>
      )}

      <p className="macro-card__desc" style={{ marginTop: 8, marginBottom: 0 }}>
        {data.description}
      </p>
    </div>
  );
}
