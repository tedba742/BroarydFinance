import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  Legend, ReferenceLine, ResponsiveContainer,
} from "recharts";
import { useYieldCurve } from "../../api/bonds";
import LoadingSpinner from "../shared/LoadingSpinner";
import ErrorBanner from "../shared/ErrorBanner";
import MetricBadge from "../shared/MetricBadge";

const COUNTRIES = ["US", "EU", "SE"] as const;
const COLORS: Record<string, string> = { US: "#388bfd", EU: "#ff9800", SE: "#4caf50" };

export default function YieldCurveChart() {
  const queries = {
    US: useYieldCurve("US"),
    EU: useYieldCurve("EU"),
    SE: useYieldCurve("SE"),
  };

  const isLoading = Object.values(queries).some((q) => q.isLoading);
  const allError = Object.values(queries).every((q) => q.error);

  if (isLoading) {
    return (
      <div style={{ display: "flex", justifyContent: "center", padding: 40 }}>
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (allError) {
    return <ErrorBanner message="Failed to load yield curve data. Is the backend running?" />;
  }

  // Build unified chart data keyed by tenor
  const tenorMap = new Map<string, { tenor: string; tenor_months: number; US?: number | null; EU?: number | null; SE?: number | null }>();

  for (const country of COUNTRIES) {
    const data = queries[country].data;
    if (!data) continue;
    for (const pt of data.curve) {
      if (!tenorMap.has(pt.tenor)) {
        tenorMap.set(pt.tenor, { tenor: pt.tenor, tenor_months: pt.tenor_months });
      }
      tenorMap.get(pt.tenor)![country] = pt.yield;
    }
  }

  const chartData = [...tenorMap.values()].sort((a, b) => a.tenor_months - b.tenor_months);

  return (
    <div>
      <div style={{ display: "flex", gap: 12, marginBottom: 16, flexWrap: "wrap" }}>
        {COUNTRIES.map((c) => {
          const d = queries[c].data;
          if (!d) return null;
          const spread = d.spread_2y_10y;
          const inverted = spread !== null && spread < 0;
          return (
            <div key={c} style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <span style={{ color: COLORS[c], fontWeight: 700, fontSize: 13 }}>{c}</span>
              {spread !== null && (
                <MetricBadge
                  label={`2/10 spread: ${spread > 0 ? "+" : ""}${spread.toFixed(2)}%`}
                  variant={inverted ? "red" : "green"}
                />
              )}
              {inverted && <MetricBadge label="Inverted" variant="red" />}
            </div>
          );
        })}
      </div>

      <ResponsiveContainer width="100%" height={320}>
        <LineChart data={chartData} margin={{ top: 4, right: 20, bottom: 4, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
          <XAxis
            dataKey="tenor"
            tick={{ fill: "var(--text-muted)", fontSize: 11 }}
            axisLine={{ stroke: "var(--border)" }}
          />
          <YAxis
            tickFormatter={(v) => `${v}%`}
            tick={{ fill: "var(--text-muted)", fontSize: 11 }}
            axisLine={{ stroke: "var(--border)" }}
            width={45}
          />
          <Tooltip
            contentStyle={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 6 }}
            labelStyle={{ color: "var(--text-primary)", fontWeight: 600 }}
            itemStyle={{ fontSize: 12 }}
            formatter={(v: number) => [`${v?.toFixed(2)}%`]}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <ReferenceLine y={0} stroke="var(--border)" strokeDasharray="4 4" />
          {COUNTRIES.map((c) => (
            <Line
              key={c}
              type="monotone"
              dataKey={c}
              stroke={COLORS[c]}
              strokeWidth={2}
              dot={{ r: 3, fill: COLORS[c] }}
              connectNulls
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
