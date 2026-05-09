import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  Legend, ResponsiveContainer,
} from "recharts";
import type { OilFuturesData } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: OilFuturesData;
}

const STRUCTURE_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  BACKWARDATION: "red",
  CONTANGO: "amber",
  FLAT: "neutral",
  UNKNOWN: "neutral",
};

const STRUCTURE_LABEL: Record<string, string> = {
  BACKWARDATION: "Backwardation",
  CONTANGO: "Contango",
  FLAT: "Flat",
  UNKNOWN: "No Data",
};

export default function OilFuturesPanel({ data }: Props) {
  // Build chart data: merge WTI and Brent curves by index
  const maxLen = Math.max(data.wti.contracts.length, data.brent.contracts.length);
  const chartData = [];
  for (let i = 0; i < maxLen; i++) {
    const wc = data.wti.contracts[i];
    const bc = data.brent.contracts[i];
    chartData.push({
      label: wc?.label ?? bc?.label ?? "",
      WTI: wc?.price ?? null,
      Brent: bc?.price ?? null,
    });
  }

  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Oil Futures Curve</h4>
        <div style={{ display: "flex", gap: 8 }}>
          <MetricBadge
            label={`WTI: ${STRUCTURE_LABEL[data.wti.structure] ?? data.wti.structure}`}
            variant={STRUCTURE_VARIANT[data.wti.structure] ?? "neutral"}
          />
          <MetricBadge
            label={`Brent: ${STRUCTURE_LABEL[data.brent.structure] ?? data.brent.structure}`}
            variant={STRUCTURE_VARIANT[data.brent.structure] ?? "neutral"}
          />
        </div>
      </div>

      {/* Key metrics */}
      <div className="macro-card__details" style={{ marginBottom: 16 }}>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">WTI Front</span>
          <span className="macro-card__detail-value">
            {data.wti.front_price !== null ? `$${data.wti.front_price.toFixed(2)}` : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">Brent Front</span>
          <span className="macro-card__detail-value">
            {data.brent.front_price !== null ? `$${data.brent.front_price.toFixed(2)}` : "—"}
          </span>
        </div>
        <div className="macro-card__detail">
          <span className="macro-card__detail-label">Brent-WTI Spread</span>
          <span className="macro-card__detail-value">
            {data.wti_brent_spread !== null ? `$${data.wti_brent_spread.toFixed(2)}` : "—"}
          </span>
        </div>
        {data.wti.spread_pct !== null && (
          <div className="macro-card__detail">
            <span className="macro-card__detail-label">WTI 12m Spread</span>
            <span className="macro-card__detail-value" style={{
              color: data.wti.spread_pct > 0 ? "var(--amber)" : data.wti.spread_pct < 0 ? "var(--red)" : "var(--text-primary)",
            }}>
              {data.wti.spread_pct > 0 ? "+" : ""}{data.wti.spread_pct.toFixed(1)}%
            </span>
          </div>
        )}
      </div>

      {/* Futures curve chart */}
      <ResponsiveContainer width="100%" height={280}>
        <LineChart data={chartData} margin={{ top: 4, right: 20, bottom: 4, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
          <XAxis
            dataKey="label"
            tick={{ fill: "var(--text-muted)", fontSize: 10 }}
            axisLine={{ stroke: "var(--border)" }}
            interval={1}
          />
          <YAxis
            tickFormatter={(v) => `$${v}`}
            tick={{ fill: "var(--text-muted)", fontSize: 11 }}
            axisLine={{ stroke: "var(--border)" }}
            width={55}
            domain={["auto", "auto"]}
          />
          <Tooltip
            contentStyle={{
              background: "var(--bg-card)",
              border: "1px solid var(--border)",
              borderRadius: 6,
            }}
            labelStyle={{ color: "var(--text-primary)", fontWeight: 600 }}
            itemStyle={{ fontSize: 12 }}
            formatter={(v: number) => [`$${v?.toFixed(2)}`]}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Line
            type="monotone"
            dataKey="WTI"
            stroke="#e65100"
            strokeWidth={2}
            dot={{ r: 3, fill: "#e65100" }}
            connectNulls
          />
          <Line
            type="monotone"
            dataKey="Brent"
            stroke="#388bfd"
            strokeWidth={2}
            dot={{ r: 3, fill: "#388bfd" }}
            connectNulls
          />
        </LineChart>
      </ResponsiveContainer>

      {/* Contract table */}
      <div style={{ marginTop: 16, overflowX: "auto" }}>
        <table className="oil-futures-table">
          <thead>
            <tr>
              <th>Contract</th>
              <th>WTI</th>
              <th>Brent</th>
              <th>Spread</th>
            </tr>
          </thead>
          <tbody>
            {chartData.map((row) => {
              const spread =
                row.WTI !== null && row.Brent !== null
                  ? (row.Brent - row.WTI).toFixed(2)
                  : null;
              return (
                <tr key={row.label}>
                  <td>{row.label}</td>
                  <td>{row.WTI !== null ? `$${row.WTI.toFixed(2)}` : "—"}</td>
                  <td>{row.Brent !== null ? `$${row.Brent.toFixed(2)}` : "—"}</td>
                  <td>{spread !== null ? `$${spread}` : "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <p className="macro-card__desc" style={{ marginTop: 12, marginBottom: 0 }}>
        {data.description}
      </p>
    </div>
  );
}
