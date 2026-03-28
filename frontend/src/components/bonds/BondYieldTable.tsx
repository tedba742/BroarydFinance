import type { BondSeries } from "../../types/bond";
import YieldSparkline from "./YieldSparkline";
import "./BondYieldTable.css";

const FLAG: Record<string, string> = {
  US: "🇺🇸", DE: "🇩🇪", FR: "🇫🇷", SE: "🇸🇪", JP: "🇯🇵", UK: "🇬🇧",
  NL: "🇳🇱", NO: "🇳🇴", DK: "🇩🇰", FI: "🇫🇮",
};

interface Props {
  bonds: BondSeries[];
  compact?: boolean;
}

function fmtYield(v: number | null): string {
  if (v === null) return "—";
  return `${v.toFixed(2)}%`;
}

function fmtChange(v: number | null): JSX.Element {
  if (v === null) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  // For bonds: rising yields = red (bad for bondholders), falling = green
  const color = v > 0 ? "var(--red)" : v < 0 ? "var(--green-bright)" : "var(--text-muted)";
  const sign = v > 0 ? "+" : "";
  return <span style={{ color }}>{sign}{v.toFixed(2)}</span>;
}

export default function BondYieldTable({ bonds, compact }: Props) {
  // Sort: US first, then alphabetical
  const sorted = [...bonds].sort((a, b) => {
    if (a.country === "US") return -1;
    if (b.country === "US") return 1;
    return a.country.localeCompare(b.country);
  });

  const rows = compact ? sorted.filter((b) => b.tenor === "10Y") : sorted;

  return (
    <div className="bond-table-wrap">
      <table className="bond-table">
        <thead>
          <tr>
            <th>Country</th>
            <th>Tenor</th>
            <th>Yield</th>
            <th>1D</th>
            <th>1W</th>
            <th>1M</th>
            <th>3M</th>
            <th>1Y</th>
            {!compact && <th>Trend</th>}
            {!compact && <th>Source</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((b) => (
            <tr key={`${b.country}-${b.tenor}`} className={b.stale ? "bond-table__stale" : ""}>
              <td>
                <span className="bond-table__flag">{FLAG[b.country] ?? b.country}</span>
                {b.country}
                {b.stale && <span className="bond-table__stale-tag">est.</span>}
              </td>
              <td>{b.tenor}</td>
              <td className="bond-table__yield">{fmtYield(b.current_yield)}</td>
              <td>{fmtChange(b.change_1d)}</td>
              <td>{fmtChange(b.change_1w)}</td>
              <td>{fmtChange(b.change_1m)}</td>
              <td>{fmtChange(b.change_3m)}</td>
              <td>{fmtChange(b.change_1y)}</td>
              {!compact && (
                <td>
                  <YieldSparkline data={b.history} positive={(b.change_1y ?? 0) > 0} />
                </td>
              )}
              {!compact && (
                <td>
                  <span className="bond-table__source">{b.source}</span>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
