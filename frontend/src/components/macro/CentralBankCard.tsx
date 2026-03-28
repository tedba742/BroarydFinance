import type { CentralBankData, CentralBankEntry } from "../../api/macro";
import "./MacroCards.css";

interface Props {
  data: CentralBankData;
}

function fmtPct(v: number | null): JSX.Element {
  if (v === null) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const color = v > 0 ? "var(--green-bright)" : v < 0 ? "var(--red)" : "var(--text-muted)";
  const sign = v > 0 ? "+" : "";
  return <span style={{ color }}>{sign}{v}%</span>;
}

function BankSection({ bank }: { bank: CentralBankEntry }) {
  const history = bank.history;
  const symbol = bank.currency === "USD" ? "$" : "€";

  // Chart scaling
  const values = history.map((h) => h.value);
  const max = Math.max(...(values.length ? values : [0]));
  const min = Math.min(...(values.length ? values : [0]));
  const range = max - min || 1;
  const w = values.length;

  return (
    <div className="cb-section">
      <div className="cb-section__header">
        <span className="cb-section__label">{bank.label}</span>
        <span className="cb-section__value">
          {bank.current_t !== null ? `${symbol}${bank.current_t}T` : "—"}
        </span>
      </div>

      {/* Full history chart */}
      {values.length > 1 && (
        <svg className="cb-chart" viewBox={`0 0 ${w} 50`} preserveAspectRatio="none">
          <defs>
            <linearGradient id={`grad-${bank.currency}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={bank.currency === "USD" ? "var(--accent-blue)" : "var(--amber)"} stopOpacity="0.3" />
              <stop offset="100%" stopColor={bank.currency === "USD" ? "var(--accent-blue)" : "var(--amber)"} stopOpacity="0.02" />
            </linearGradient>
          </defs>
          <polygon
            fill={`url(#grad-${bank.currency})`}
            points={`0,50 ${values.map((v, i) => `${i},${50 - ((v - min) / range) * 46}`).join(" ")} ${w - 1},50`}
          />
          <polyline
            fill="none"
            stroke={bank.currency === "USD" ? "var(--accent-blue)" : "var(--amber)"}
            strokeWidth="1.2"
            points={values.map((v, i) => `${i},${50 - ((v - min) / range) * 46}`).join(" ")}
          />
        </svg>
      )}

      <div className="cb-section__stats">
        <div className="cb-section__stat">
          <span className="cb-section__stat-label">Peak</span>
          <span className="cb-section__stat-value">{symbol}{bank.peak_t}T</span>
        </div>
        <div className="cb-section__stat">
          <span className="cb-section__stat-label">From Peak</span>
          <span className="cb-section__stat-value">{fmtPct(bank.from_peak_pct)}</span>
        </div>
        <div className="cb-section__stat">
          <span className="cb-section__stat-label">1Y</span>
          <span className="cb-section__stat-value">{fmtPct(bank.change_1y_pct)}</span>
        </div>
        <div className="cb-section__stat">
          <span className="cb-section__stat-label">3Y</span>
          <span className="cb-section__stat-value">{fmtPct(bank.change_3y_pct)}</span>
        </div>
      </div>

      {bank.milestones.length > 0 && (
        <div className="cb-section__milestones">
          {bank.milestones.map((m) => (
            <span key={m.year} className="cb-section__milestone">
              {m.year}: {symbol}{m.value_t}T
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

export default function CentralBankCard({ data }: Props) {
  return (
    <div className="macro-card">
      <h4 className="macro-card__title" style={{ marginBottom: 16 }}>Central Bank Balance Sheets</h4>
      <div className="cb-grid">
        <BankSection bank={data.fed} />
        <BankSection bank={data.ecb} />
      </div>
    </div>
  );
}
