import type { HousingStartsData, HousingEntry } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: HousingStartsData;
}

const SIGNAL_V: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  BOOM: "green",
  EXPANSION: "green",
  STABLE: "light-green",
  SLOWING: "amber",
  CONTRACTION: "red",
  UNKNOWN: "neutral",
};

function MiniChart({ history, color }: { history: { date: string; value: number }[]; color: string }) {
  if (!history || history.length < 2) return null;
  const vals = history.map((h) => h.value);
  const max = Math.max(...vals);
  const min = Math.min(...vals);
  const range = max - min || 1;
  const w = vals.length;
  return (
    <svg viewBox={`0 0 ${w} 44`} preserveAspectRatio="none" style={{ height: 36, width: "100%" }}>
      <defs>
        <linearGradient id={`grad-hs-${color.replace(/[^a-z0-9]/g, "")}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.15" />
          <stop offset="100%" stopColor={color} stopOpacity="0.02" />
        </linearGradient>
      </defs>
      <polygon
        fill={`url(#grad-hs-${color.replace(/[^a-z0-9]/g, "")})`}
        points={`0,44 ${vals.map((v, i) => `${i},${44 - ((v - min) / range) * 40}`).join(" ")} ${w - 1},44`}
      />
      <polyline fill="none" stroke={color} strokeWidth="1.2"
        points={vals.map((v, i) => `${i},${44 - ((v - min) / range) * 40}`).join(" ")} />
    </svg>
  );
}

function fmtPct(v: number | null): JSX.Element {
  if (v === null || v === undefined) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const color = v >= 0 ? "var(--green-bright)" : "var(--red)";
  return <span style={{ color }}>{v >= 0 ? "+" : ""}{v.toFixed(1)}%</span>;
}

function HousingRow({ label, entry, color }: { label: string; entry: HousingEntry; color: string }) {
  if (!entry) return null;
  const sig = entry.signal ?? "UNKNOWN";
  return (
    <div className="regime-signal">
      <div className="regime-signal__header">
        <span className="regime-signal__name">{label}</span>
        <MetricBadge label={sig.replace(/_/g, " ")} variant={SIGNAL_V[sig] ?? "neutral"} />
      </div>
      <div style={{ display: "flex", alignItems: "baseline", gap: 8, margin: "2px 0" }}>
        <span style={{ fontSize: 24, fontWeight: 700, fontVariantNumeric: "tabular-nums" }}>
          {entry.value !== null ? `${entry.value.toFixed(0)}K` : "—"}
        </span>
      </div>
      <div style={{ display: "flex", gap: 16, fontSize: 12, marginBottom: 4 }}>
        <span>YoY {fmtPct(entry.yoy_pct)}</span>
        {entry.mom_pct !== undefined && <span>MoM {fmtPct(entry.mom_pct)}</span>}
      </div>
      <MiniChart history={entry.history} color={color} />
    </div>
  );
}

export default function HousingStartsCard({ data }: Props) {
  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Housing Starts</h4>
        <MetricBadge
          label={(data.housing_starts?.signal ?? "UNKNOWN").replace(/_/g, " ")}
          variant={SIGNAL_V[data.housing_starts?.signal] ?? "neutral"}
        />
      </div>
      <p className="macro-card__desc">{data.description}</p>

      {data.starts_to_permits_ratio !== null && (
        <div style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 12 }}>
          Starts/Permits ratio:{" "}
          <span style={{
            fontWeight: 600,
            color: data.starts_to_permits_ratio >= 1 ? "var(--green-bright)" : "var(--amber)",
          }}>
            {data.starts_to_permits_ratio.toFixed(2)}
          </span>
          <span style={{ marginLeft: 6 }}>
            ({data.starts_to_permits_ratio >= 1 ? "builders confident" : "builders cautious"})
          </span>
        </div>
      )}

      <div className="regime-signals">
        <HousingRow label="Total Housing Starts" entry={data.housing_starts} color="var(--accent-blue)" />
        <HousingRow label="Single-Family Starts" entry={data.single_family} color="var(--green-bright)" />
      </div>
    </div>
  );
}
