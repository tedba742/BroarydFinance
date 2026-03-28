import type { CommodityData, OilInfo } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Props {
  data: CommodityData;
}

const CG_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  RISK_ON: "green",
  NEUTRAL: "amber",
  RISK_OFF: "red",
  UNKNOWN: "neutral",
};

const CG_LABEL: Record<string, string> = {
  RISK_ON: "Risk On",
  NEUTRAL: "Neutral",
  RISK_OFF: "Risk Off",
  UNKNOWN: "No Data",
};

function fmtChange(v: number | null): JSX.Element {
  if (v === null || v === undefined) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const color = v >= 0 ? "var(--green-bright)" : "var(--red)";
  const sign = v >= 0 ? "+" : "";
  return <span style={{ color }}>{sign}{v.toFixed(1)}%</span>;
}

function OilCard({ label, oil }: { label: string; oil: OilInfo }) {
  return (
    <div className="commodity-oil-card">
      <div className="commodity-oil-card__header">
        <span className="commodity-oil-card__label">{label}</span>
        <span className="commodity-oil-card__price">
          {oil.price !== null ? `$${oil.price.toFixed(2)}` : "—"}
        </span>
      </div>
      <div className="commodity-oil-card__changes">
        <div className="commodity-oil-card__change">
          <span className="commodity-oil-card__period">1D</span>
          {fmtChange(oil.change_1d)}
        </div>
        <div className="commodity-oil-card__change">
          <span className="commodity-oil-card__period">1W</span>
          {fmtChange(oil.change_1w)}
        </div>
        <div className="commodity-oil-card__change">
          <span className="commodity-oil-card__period">1M</span>
          {fmtChange(oil.change_1m)}
        </div>
      </div>
    </div>
  );
}

export default function CommodityPanel({ data }: Props) {
  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Commodities</h4>
      </div>

      {/* Copper/Gold Ratio */}
      <div className="commodity-ratio">
        <div className="commodity-ratio__header">
          <span className="commodity-ratio__label">Copper / Gold Ratio</span>
          <MetricBadge
            label={CG_LABEL[data.cg_signal] ?? data.cg_signal}
            variant={CG_VARIANT[data.cg_signal] ?? "neutral"}
          />
        </div>
        <div className="commodity-ratio__value">
          {data.copper_gold_ratio !== null ? data.copper_gold_ratio.toFixed(2) : "—"}
        </div>
        <div className="commodity-ratio__prices">
          <span>Copper: {data.copper_price !== null ? `$${data.copper_price}` : "—"}</span>
          <span>Gold: {data.gold_price !== null ? `$${data.gold_price.toLocaleString()}` : "—"}</span>
        </div>
        <span className="regime-signal__context">
          {"High ratio = growth optimism | Low ratio = risk aversion"}
        </span>
      </div>

      {/* Oil */}
      <div className="commodity-oil-grid">
        <OilCard label="WTI Crude" oil={data.wti} />
        <OilCard label="Brent Crude" oil={data.brent} />
      </div>
    </div>
  );
}
