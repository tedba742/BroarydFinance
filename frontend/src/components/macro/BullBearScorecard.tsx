import { useState } from "react";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";

interface Indicator {
  name: string;
  signal: string;
  value: string;
  reason: string;
}

interface CategoryData {
  signal: string;
  bull: number;
  neutral: number;
  bear: number;
  total: number;
  indicators: Indicator[];
}

interface Props {
  data: {
    overall_signal: string;
    bull_count: number;
    bear_count: number;
    neutral_count: number;
    total: number;
    bull_pct: number;
    bear_pct: number;
    net_score: number;
    categories: Record<string, CategoryData>;
    description: string;
  };
}

const SIGNAL_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  BULLISH: "green",
  LEAN_BULLISH: "green",
  NEUTRAL: "neutral",
  LEAN_BEARISH: "red",
  BEARISH: "red",
};

const SIGNAL_LABEL: Record<string, string> = {
  BULLISH: "Bullish",
  LEAN_BULLISH: "Lean Bullish",
  NEUTRAL: "Neutral",
  LEAN_BEARISH: "Lean Bearish",
  BEARISH: "Bearish",
};

const CAT_ORDER = ["Liquidity", "Credit", "Valuation", "Growth", "Sentiment", "Momentum", "Other"];

function SignalDot({ signal }: { signal: string }) {
  const color =
    signal === "BULLISH" ? "var(--green-bright)" :
    signal === "BEARISH" ? "var(--red)" :
    "var(--text-muted)";
  return <span style={{ color, fontSize: 11 }}>&#9679;</span>;
}

function CategoryBar({ cat, data }: { cat: string; data: CategoryData }) {
  const [open, setOpen] = useState(false);
  const total = data.total;
  const bullW = (data.bull / total) * 100;
  const neutW = (data.neutral / total) * 100;
  const bearW = (data.bear / total) * 100;

  return (
    <div className="bb-category">
      <div className="bb-category__header" onClick={() => setOpen(!open)} style={{ cursor: "pointer" }}>
        <div className="bb-category__left">
          <span className="bb-category__name">{cat}</span>
          <MetricBadge
            label={SIGNAL_LABEL[data.signal] ?? data.signal}
            variant={SIGNAL_VARIANT[data.signal] ?? "neutral"}
          />
        </div>
        <div className="bb-category__counts">
          <span style={{ color: "var(--green-bright)" }}>{data.bull}</span>
          <span style={{ color: "var(--text-muted)" }}>{data.neutral}</span>
          <span style={{ color: "var(--red)" }}>{data.bear}</span>
          <span style={{ color: "var(--text-muted)", fontSize: 10, marginLeft: 4 }}>
            {open ? "▲" : "▼"}
          </span>
        </div>
      </div>

      {/* Stacked bar */}
      <div className="bb-category__bar">
        {data.bull > 0 && (
          <div className="bb-category__bar-seg bb-category__bar-seg--bull" style={{ width: `${bullW}%` }} />
        )}
        {data.neutral > 0 && (
          <div className="bb-category__bar-seg bb-category__bar-seg--neut" style={{ width: `${neutW}%` }} />
        )}
        {data.bear > 0 && (
          <div className="bb-category__bar-seg bb-category__bar-seg--bear" style={{ width: `${bearW}%` }} />
        )}
      </div>

      {/* Expandable indicator list */}
      {open && (
        <div className="bb-category__indicators">
          {data.indicators.map((ind) => (
            <div key={ind.name} className="bb-indicator">
              <div className="bb-indicator__left">
                <SignalDot signal={ind.signal} />
                <span className="bb-indicator__name">{ind.name}</span>
              </div>
              <span className="bb-indicator__value">{ind.value}</span>
              <span className="bb-indicator__reason">{ind.reason}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function BullBearScorecard({ data }: Props) {
  const { overall_signal, bull_count, bear_count, neutral_count, total, bull_pct, bear_pct, net_score } = data;

  return (
    <div className="macro-card bb-scorecard">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Bull / Bear Scorecard</h4>
        <MetricBadge
          label={SIGNAL_LABEL[overall_signal] ?? overall_signal}
          variant={SIGNAL_VARIANT[overall_signal] ?? "neutral"}
        />
      </div>

      {/* Headline gauge */}
      <div className="bb-headline">
        <div className="bb-headline__gauge">
          <div className="bb-headline__bar">
            <div
              className="bb-headline__bar-bull"
              style={{ width: `${bull_pct}%` }}
            />
            <div
              className="bb-headline__bar-bear"
              style={{ width: `${bear_pct}%` }}
            />
          </div>
          <div className="bb-headline__labels">
            <span style={{ color: "var(--green-bright)" }}>{bull_count} Bull ({bull_pct}%)</span>
            <span style={{ color: "var(--text-muted)" }}>{neutral_count} Neutral</span>
            <span style={{ color: "var(--red)" }}>{bear_count} Bear ({bear_pct}%)</span>
          </div>
        </div>
        <div className="bb-headline__net">
          <span className="bb-headline__net-label">Net</span>
          <span
            className="bb-headline__net-value"
            style={{
              color: net_score > 0 ? "var(--green-bright)" : net_score < 0 ? "var(--red)" : "var(--text-muted)",
            }}
          >
            {net_score > 0 ? "+" : ""}{net_score}
          </span>
        </div>
      </div>

      <p className="macro-card__desc">{data.description}</p>

      {/* Category breakdown */}
      <div className="bb-categories">
        {CAT_ORDER.map((cat) => {
          const catData = data.categories[cat];
          if (!catData) return null;
          return <CategoryBar key={cat} cat={cat} data={catData} />;
        })}
      </div>
    </div>
  );
}
