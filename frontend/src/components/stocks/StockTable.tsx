import type { StockSummary } from "../../api/stocks";
import "./StockTable.css";

interface Props {
  stocks: StockSummary[];
  sortBy: string;
  sortDir: string;
  onSort: (field: string) => void;
  selectedIds?: Set<string>;
  onToggleSelect?: (id: string) => void;
}

function fmt(v: number | null, dec = 1, suffix = ""): string {
  if (v === null || v === undefined) return "—";
  return `${v.toFixed(dec)}${suffix}`;
}

function fmtChange(v: number | null): JSX.Element {
  if (v === null || v === undefined) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const color = v >= 0 ? "var(--green-bright)" : "var(--red)";
  const sign = v >= 0 ? "+" : "";
  return <span style={{ color }}>{sign}{v.toFixed(1)}%</span>;
}

function fmtCap(v: number | null): string {
  if (v === null || v === undefined) return "—";
  if (v >= 1000) return `${(v / 1000).toFixed(1)}T`;
  return `${v.toFixed(0)}B`;
}

const COLUMNS: { label: string; field: string; render: (s: StockSummary) => JSX.Element | string }[] = [
  { label: "Company", field: "name", render: (s) => <><div className="stock-table__name">{s.name}</div></> },
  { label: "Price", field: "price", render: (s) => <span className="stock-table__price">{fmt(s.price, 2)}</span> },
  { label: "Mkt Cap", field: "market_cap_bn", render: (s) => fmtCap(s.market_cap_bn) },
  { label: "P/E", field: "pe_ratio", render: (s) => fmt(s.pe_ratio, 1, "x") },
  { label: "P/E 3Y", field: "pe_3y_avg", render: (s) => fmt(s.pe_3y_avg, 1, "x") },
  { label: "PEG", field: "peg_ratio", render: (s) => fmt(s.peg_ratio, 1) },
  { label: "Div %", field: "dividend_yield", render: (s) => fmt(s.dividend_yield, 1, "%") },
  { label: "Margin", field: "profit_margin", render: (s) => fmt(s.profit_margin, 1, "%") },
  { label: "EPS Gr.", field: "earnings_growth_1y", render: (s) => fmtChange(s.earnings_growth_1y) },
  { label: "3M", field: "price_change_3m", render: (s) => fmtChange(s.price_change_3m) },
  { label: "1Y", field: "price_change_1y", render: (s) => fmtChange(s.price_change_1y) },
  { label: "Shares 3Y", field: "share_change_3y", render: (s) => fmtChange(s.share_change_3y) },
];

export default function StockTable({ stocks, sortBy, sortDir, onSort, selectedIds, onToggleSelect }: Props) {
  const selectable = selectedIds !== undefined && onToggleSelect !== undefined;

  return (
    <div className="stock-table-wrap">
      <table className="stock-table">
        <thead>
          <tr>
            {selectable && <th className="stock-table__check-col" />}
            {COLUMNS.map((col) => (
              <th
                key={col.field}
                className="stock-table__sortable"
                onClick={() => onSort(col.field)}
              >
                {col.label}
                {sortBy === col.field && (
                  <span className="stock-table__sort-arrow">
                    {sortDir === "asc" ? " ▲" : " ▼"}
                  </span>
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {stocks.map((s) => (
            <tr key={s.id} className={selectable && selectedIds.has(s.id) ? "stock-table__row--selected" : ""}>
              {selectable && (
                <td className="stock-table__check-col">
                  <input
                    type="checkbox"
                    checked={selectedIds.has(s.id)}
                    onChange={() => onToggleSelect(s.id)}
                  />
                </td>
              )}
              {COLUMNS.map((col) => (
                <td key={col.field}>{col.render(s)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
