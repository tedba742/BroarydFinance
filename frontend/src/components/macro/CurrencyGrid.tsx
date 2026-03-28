import type { CurrencyData } from "../../api/macro";
import "./MacroCards.css";

interface Props {
  currencies: CurrencyData[];
}

function fmtChange(v: number | null): { text: string; color: string } {
  if (v === null) return { text: "—", color: "var(--text-muted)" };
  const sign = v >= 0 ? "+" : "";
  return {
    text: `${sign}${v.toFixed(2)}%`,
    color: v >= 0 ? "var(--green-bright)" : "var(--red)",
  };
}

export default function CurrencyGrid({ currencies }: Props) {
  return (
    <div className="currency-grid">
      {currencies.map((c) => {
        const d1 = fmtChange(c.change_1d);
        const w1 = fmtChange(c.change_1w);
        const m1 = fmtChange(c.change_1m);
        return (
          <div key={c.pair} className="currency-card">
            <div className="currency-card__header">
              <span className="currency-card__flag">{c.flag}</span>
              <span className="currency-card__pair">{c.pair}</span>
            </div>
            <div className="currency-card__rate">
              {c.rate !== null ? c.rate.toFixed(4) : "—"}
            </div>
            <div className="currency-card__changes">
              <div className="currency-card__change">
                <span className="currency-card__label">1D</span>
                <span style={{ color: d1.color }}>{d1.text}</span>
              </div>
              <div className="currency-card__change">
                <span className="currency-card__label">1W</span>
                <span style={{ color: w1.color }}>{w1.text}</span>
              </div>
              <div className="currency-card__change">
                <span className="currency-card__label">1M</span>
                <span style={{ color: m1.color }}>{m1.text}</span>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
