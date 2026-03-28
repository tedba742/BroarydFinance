import type { StockData } from "../../types/stock";
import MetricBadge from "../shared/MetricBadge";
import "./StockDetailCard.css";

interface Props {
  data: StockData;
}

function fmt(v: number | null, dec = 2, suffix = ""): string {
  if (v === null) return "—";
  return `${v.toFixed(dec)}${suffix}`;
}

export default function StockDetailCard({ data }: Props) {
  const changePos = (data.change_pct ?? 0) >= 0;
  const pe = data.pe_ratio;
  const bondYield = data.relevant_bond_yield;

  const durationWarning = pe !== null && pe > 25 && bondYield !== null && bondYield > 4.0;
  const erp = pe && pe > 0 && bondYield ? round((100 / pe) - bondYield, 2) : null;

  return (
    <div className="stock-detail">
      <div className="stock-detail__top">
        <div>
          <div className="stock-detail__ticker">{data.ticker}</div>
          <div className="stock-detail__name">{data.name ?? "—"}</div>
        </div>
        <div className="stock-detail__price-block">
          <span className="stock-detail__price">
            {data.price !== null
              ? data.price.toLocaleString("en-US", { maximumFractionDigits: 2 })
              : "—"}
            {data.currency && <span className="stock-detail__currency"> {data.currency}</span>}
          </span>
          <span
            className="stock-detail__change"
            style={{ color: changePos ? "var(--green-bright)" : "var(--red)" }}
          >
            {data.change_pct !== null
              ? `${changePos ? "+" : ""}${data.change_pct.toFixed(2)}%`
              : "—"}
          </span>
        </div>
      </div>

      <div className="stock-detail__grid">
        <div className="stock-detail__metric">
          <span className="stock-detail__label">P/E Ratio</span>
          <span className="stock-detail__value">{fmt(pe, 1, "x")}</span>
        </div>
        <div className="stock-detail__metric">
          <span className="stock-detail__label">P/E 3Y Avg</span>
          <span className="stock-detail__value">{fmt(data.pe_3y_avg, 1, "x")}</span>
        </div>
        <div className="stock-detail__metric">
          <span className="stock-detail__label">PEG Ratio</span>
          <span className="stock-detail__value">{fmt(data.peg_ratio, 1)}</span>
        </div>
        <div className="stock-detail__metric">
          <span className="stock-detail__label">Market Cap</span>
          <span className="stock-detail__value">{data.market_cap_bn !== null ? `$${data.market_cap_bn}B` : "—"}</span>
        </div>
        <div className="stock-detail__metric">
          <span className="stock-detail__label">Dividend Yield</span>
          <span className="stock-detail__value">{fmt(data.dividend_yield, 1, "%")}</span>
        </div>
        <div className="stock-detail__metric">
          <span className="stock-detail__label">Profit Margin</span>
          <span className="stock-detail__value">{fmt(data.profit_margin, 1, "%")}</span>
        </div>
        <div className="stock-detail__metric">
          <span className="stock-detail__label">Earnings Growth 1Y</span>
          <span className="stock-detail__value">{fmt(data.earnings_growth_1y, 1, "%")}</span>
        </div>
        <div className="stock-detail__metric">
          <span className="stock-detail__label">Country</span>
          <span className="stock-detail__value">{data.country ?? "—"}</span>
        </div>
        <div className="stock-detail__metric">
          <span className="stock-detail__label">10Y Bond Yield</span>
          <span className="stock-detail__value">{fmt(bondYield, 2, "%")}</span>
        </div>
        <div className="stock-detail__metric">
          <span className="stock-detail__label">Earnings Yield</span>
          <span className="stock-detail__value">{pe && pe > 0 ? `${(100 / pe).toFixed(2)}%` : "—"}</span>
        </div>
        <div className="stock-detail__metric">
          <span className="stock-detail__label">Stock ERP</span>
          <span
            className="stock-detail__value"
            style={{ color: erp !== null ? (erp > 0 ? "var(--green-bright)" : "var(--red)") : undefined }}
          >
            {erp !== null ? `${erp > 0 ? "+" : ""}${erp.toFixed(2)}%` : "—"}
          </span>
        </div>
      </div>

      <div className="stock-detail__badges">
        {durationWarning && (
          <MetricBadge label="High-duration — rate sensitive" variant="amber" />
        )}
        {erp !== null && erp < 0 && (
          <MetricBadge label="Bonds outperform (negative ERP)" variant="red" />
        )}
        {erp !== null && erp > 3 && (
          <MetricBadge label="Strong ERP" variant="green" />
        )}
      </div>
    </div>
  );
}

function round(v: number, dec: number): number {
  const f = Math.pow(10, dec);
  return Math.round(v * f) / f;
}
