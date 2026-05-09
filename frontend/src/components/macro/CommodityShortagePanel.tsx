import type { CommodityShortageData, ShortageComm } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: CommodityShortageData;
}

const SIGNAL_V: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  NORMAL: "green",
  OVERSUPPLY: "green",
  TIGHTENING: "amber",
  SHORTAGE_RISK: "red",
  SEVERE: "red",
  STRONG_DEMAND: "red",
  WEAK: "amber",
  RECESSION_RISK: "red",
  RISK_ON: "green",
  RISK_OFF: "red",
  NEUTRAL: "light-green",
  UNKNOWN: "neutral",
};

function badge(signal: string) {
  return SIGNAL_V[signal] ?? "neutral";
}

function fmtPct(v: number | null): JSX.Element {
  if (v === null || v === undefined) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const color = v >= 0 ? "var(--green-bright)" : "var(--red)";
  return <span style={{ color }}>{v >= 0 ? "+" : ""}{v.toFixed(1)}%</span>;
}

function MiniChart({ history, color }: { history: { date: string; value: number }[]; color: string }) {
  if (!history || history.length < 2) return null;
  const vals = history.map((h) => h.value);
  const max = Math.max(...vals);
  const min = Math.min(...vals);
  const range = max - min || 1;
  const w = vals.length;
  return (
    <svg className="cb-chart" viewBox={`0 0 ${w} 40`} preserveAspectRatio="none" style={{ height: 32, width: "100%" }}>
      <defs>
        <linearGradient id={`grad-cs-${color.replace(/[^a-z0-9]/g, "")}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.18" />
          <stop offset="100%" stopColor={color} stopOpacity="0.02" />
        </linearGradient>
      </defs>
      <polygon
        fill={`url(#grad-cs-${color.replace(/[^a-z0-9]/g, "")})`}
        points={`0,40 ${vals.map((v, i) => `${i},${40 - ((v - min) / range) * 36}`).join(" ")} ${w - 1},40`}
      />
      <polyline
        fill="none" stroke={color} strokeWidth="1.2"
        points={vals.map((v, i) => `${i},${40 - ((v - min) / range) * 36}`).join(" ")}
      />
    </svg>
  );
}

function CommRow({ label, comm, color }: { label: string; comm: ShortageComm; color: string }) {
  if (!comm || (comm.price === null && (!comm.history || comm.history.length === 0))) return null;
  const sig = comm.signal ?? "UNKNOWN";
  return (
    <div className="regime-signal">
      <div className="regime-signal__header">
        <span className="regime-signal__name">{label}</span>
        <MetricBadge label={sig.replace(/_/g, " ")} variant={badge(sig)} />
      </div>
      <div style={{ display: "flex", alignItems: "baseline", gap: 8, margin: "4px 0" }}>
        <span style={{ fontSize: 24, fontWeight: 700, fontVariantNumeric: "tabular-nums" }}>
          {comm.price !== null ? `$${comm.price.toFixed(2)}` : "—"}
        </span>
        {comm.volatility !== null && (
          <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
            vol {comm.volatility.toFixed(0)}%
          </span>
        )}
      </div>
      <div style={{ display: "flex", gap: 16, fontSize: 12 }}>
        <span>1D {fmtPct(comm.change_1d)}</span>
        <span>1W {fmtPct(comm.change_1w)}</span>
        <span>1M {fmtPct(comm.change_1m)}</span>
        <span>3M {fmtPct(comm.change_3m)}</span>
      </div>
      <MiniChart history={comm.history} color={color} />
    </div>
  );
}

const SCORE_COLOR = (s: number) =>
  s >= 7 ? "var(--red)" : s >= 4 ? "var(--amber)" : "var(--green-bright)";

export default function CommodityShortagePanel({ data }: Props) {
  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Commodity Shortage Monitor</h4>
        <MetricBadge
          label={(data.shortage_signal ?? "UNKNOWN").replace(/_/g, " ")}
          variant={badge(data.shortage_signal ?? "UNKNOWN")}
        />
      </div>

      {/* Aggregate score */}
      <div style={{ display: "flex", alignItems: "baseline", gap: 8, marginBottom: 4 }}>
        <span style={{ fontSize: 42, fontWeight: 800, color: SCORE_COLOR(data.shortage_score), fontVariantNumeric: "tabular-nums" }}>
          {data.shortage_score}
        </span>
        <span style={{ fontSize: 18, color: "var(--text-muted)" }}>/10</span>
      </div>
      <p className="macro-card__desc">{data.description}</p>

      {/* Score bar */}
      <div style={{ height: 5, borderRadius: 3, background: "var(--surface-2)", marginBottom: 16, overflow: "hidden" }}>
        <div style={{ height: "100%", borderRadius: 3, width: `${data.shortage_score * 10}%`, background: SCORE_COLOR(data.shortage_score), transition: "width 0.3s" }} />
      </div>

      {/* Copper/Gold ratio */}
      {data.copper_gold_ratio && (
        <div className="regime-signal" style={{ marginBottom: 12 }}>
          <div className="regime-signal__header">
            <span className="regime-signal__name">Copper / Gold Ratio</span>
            <MetricBadge label={(data.copper_gold_ratio.signal ?? "UNKNOWN").replace(/_/g, " ")} variant={badge(data.copper_gold_ratio.signal ?? "UNKNOWN")} />
          </div>
          <div style={{ fontSize: 20, fontWeight: 700, fontVariantNumeric: "tabular-nums" }}>
            {data.copper_gold_ratio.ratio !== null ? data.copper_gold_ratio.ratio.toFixed(2) : "—"}
          </div>
          <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
            Cu: ${data.copper_gold_ratio.copper_price ?? "—"} | Au: ${data.copper_gold_ratio.gold_price?.toLocaleString() ?? "—"}
          </div>
        </div>
      )}

      {/* Baltic Dry */}
      {data.baltic_dry && data.baltic_dry.value !== null && (
        <div className="regime-signal" style={{ marginBottom: 12 }}>
          <div className="regime-signal__header">
            <span className="regime-signal__name">Baltic Dry Index</span>
            <MetricBadge label={(data.baltic_dry.signal ?? "UNKNOWN").replace(/_/g, " ")} variant={badge(data.baltic_dry.signal ?? "UNKNOWN")} />
          </div>
          <div style={{ fontSize: 20, fontWeight: 700 }}>
            {data.baltic_dry.value?.toLocaleString() ?? "—"}
          </div>
          <span style={{ fontSize: 11 }}>1M {fmtPct(data.baltic_dry.change_1m)}</span>
          <MiniChart history={data.baltic_dry.history} color="var(--accent-blue)" />
        </div>
      )}

      {/* CRB Index */}
      {data.crb_index && data.crb_index.value !== null && (
        <div className="regime-signal" style={{ marginBottom: 12 }}>
          <div className="regime-signal__header">
            <span className="regime-signal__name">CRB Commodity Index</span>
            <MetricBadge label={(data.crb_index.signal ?? "UNKNOWN").replace(/_/g, " ")} variant={badge(data.crb_index.signal ?? "UNKNOWN")} />
          </div>
          <div style={{ fontSize: 20, fontWeight: 700 }}>
            {data.crb_index.value?.toFixed(1) ?? "—"}
          </div>
          <div style={{ display: "flex", gap: 16, fontSize: 12 }}>
            <span>1M {fmtPct(data.crb_index.change_1m)}</span>
            <span>3M {fmtPct(data.crb_index.change_3m)}</span>
          </div>
          <MiniChart history={data.crb_index.history} color="var(--amber)" />
        </div>
      )}

      {/* Individual commodities */}
      <div className="regime-signals">
        {data.commodities.oil && <CommRow label="Crude Oil (WTI)" comm={data.commodities.oil} color="var(--amber)" />}
        {data.commodities.copper && <CommRow label="Copper" comm={data.commodities.copper} color="#b87333" />}
        {data.commodities.natural_gas && <CommRow label="Natural Gas" comm={data.commodities.natural_gas} color="var(--accent-blue)" />}
        {data.commodities.lumber && <CommRow label="Lumber" comm={data.commodities.lumber} color="var(--green-bright)" />}
      </div>
    </div>
  );
}
