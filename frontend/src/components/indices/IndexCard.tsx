import type { IndexData } from "../../types/index";
import "./IndexCard.css";

interface Props {
  index: IndexData;
}

const INDEX_FLAG: Record<string, string> = {
  "^spx": "🇺🇸", "^ndq": "🇺🇸",
  "^dax": "🇩🇪", "^ukx": "🇬🇧", "^cac": "🇫🇷",
  "^omxs30": "🇸🇪", "^tsx": "🇨🇦",
};

function fmtChange(v: number | null): { text: string; color: string } {
  if (v === null) return { text: "—", color: "var(--text-muted)" };
  const sign = v >= 0 ? "+" : "";
  return {
    text: `${sign}${v.toFixed(2)}%`,
    color: v >= 0 ? "var(--green-bright)" : "var(--red)",
  };
}

export default function IndexCard({ index }: Props) {
  const d1 = fmtChange(index.change_pct);
  const w1 = fmtChange(index.change_1w);
  const m1 = fmtChange(index.change_1m);
  const ytd = fmtChange(index.change_ytd);

  return (
    <div className="index-card">
      <div className="index-card__header">
        <span className="index-card__region">{INDEX_FLAG[index.ticker] ?? ""}</span>
        <span className="index-card__name">{index.name}</span>
      </div>
      <div className="index-card__price">
        {index.price !== null
          ? index.price.toLocaleString("en-US", { maximumFractionDigits: 0 })
          : "—"}
        <span className="index-card__currency"> {index.currency}</span>
      </div>
      <div className="index-card__changes">
        <div className="index-card__change-item">
          <span className="index-card__change-label">1D</span>
          <span style={{ color: d1.color }}>{d1.text}</span>
        </div>
        <div className="index-card__change-item">
          <span className="index-card__change-label">1W</span>
          <span style={{ color: w1.color }}>{w1.text}</span>
        </div>
        <div className="index-card__change-item">
          <span className="index-card__change-label">1M</span>
          <span style={{ color: m1.color }}>{m1.text}</span>
        </div>
        <div className="index-card__change-item">
          <span className="index-card__change-label">YTD</span>
          <span style={{ color: ytd.color }}>{ytd.text}</span>
        </div>
      </div>
      <div className="index-card__footer">
        <span className="index-card__pe">
          {index.pe_ratio !== null ? `P/E ${index.pe_ratio.toFixed(1)}` : "P/E —"}
        </span>
      </div>
    </div>
  );
}
