import { LineChart, Line, ResponsiveContainer } from "recharts";
import type { BondDataPoint } from "../../types/bond";

interface Props {
  data: BondDataPoint[];
  positive?: boolean;
}

export default function YieldSparkline({ data, positive }: Props) {
  if (!data || data.length < 2) {
    return <div style={{ width: 80, height: 32 }} />;
  }
  const color = positive ? "var(--red)" : "var(--green-bright)";
  return (
    <ResponsiveContainer width={80} height={32}>
      <LineChart data={data}>
        <Line
          type="monotone"
          dataKey="yield"
          stroke={color}
          dot={false}
          strokeWidth={1.5}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
