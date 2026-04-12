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

function fmtVsMa(price: number | null, ma: number | null): JSX.Element {
  if (price === null || ma === null || !ma) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const delta = (price / ma - 1) * 100;
  const color = delta >= 0 ? "var(--green-bright)" : "var(--red)";
  const sign = delta >= 0 ? "+" : "";
  return <span style={{ color }}>{sign}{delta.toFixed(1)}%</span>;
}

function fmtSpread(v: number | null): JSX.Element {
  // ROIC - WACC spread in percentage points. Color-code: green = value creator.
  if (v === null || v === undefined) return <span style={{ color: "var(--text-muted)" }}>—</span>;
  const color =
    v >= 5 ? "var(--green-bright)" :
    v >= 0 ? "var(--green)" :
    "var(--red)";
  const sign = v >= 0 ? "+" : "";
  return <span style={{ color, fontWeight: 600 }}>{sign}{v.toFixed(1)}pp</span>;
}

const QUADRANT_STYLE: Record<string, { label: string; bg: string; color: string }> = {
  compounder:       { label: "Compounder",  bg: "var(--green-bright)", color: "#022" },
  cash_cow:         { label: "Cash Cow",    bg: "var(--green)",        color: "#022" },
  neutral:          { label: "Neutral",     bg: "var(--surface-2)",    color: "var(--text)" },
  value_destroyer:  { label: "Destroyer",   bg: "var(--red)",          color: "#fff" },
  dead_money:       { label: "Dead",        bg: "var(--surface-3)",    color: "var(--text-muted)" },
  unknown:          { label: "—",           bg: "transparent",         color: "var(--text-muted)" },
};

function fmtQuadrant(q: string | null): JSX.Element {
  const style = QUADRANT_STYLE[q ?? "unknown"] ?? QUADRANT_STYLE.unknown;
  return (
    <span
      style={{
        display: "inline-block",
        padding: "2px 8px",
        borderRadius: 4,
        fontSize: "0.75rem",
        fontWeight: 600,
        background: style.bg,
        color: style.color,
        whiteSpace: "nowrap",
      }}
    >
      {style.label}
    </span>
  );
}

const COLUMNS: { label: string; field: string; render: (s: StockSummary) => JSX.Element | string }[] = [
  { label: "Company", field: "name", render: (s) => <><div className="stock-table__name">{s.name}</div></> },
  { label: "Quadrant", field: "ep_quadrant", render: (s) => fmtQuadrant(s.ep_quadrant) },
  { label: "EP 5Y", field: "ep_spread_5y", render: (s) => fmtSpread(s.ep_spread_5y) },
  { label: "EP Curr", field: "ep_spread_current", render: (s) => fmtSpread(s.ep_spread_current) },
  { label: "Sustain", field: "ep_sustainability", render: (s) => fmt(s.ep_sustainability, 2) },
  { label: "Price", field: "price", render: (s) => <span className="stock-table__price">{fmt(s.price, 2)}</span> },
  { label: "vs MA200", field: "ma_200d", render: (s) => fmtVsMa(s.price, s.ma_200d) },
  { label: "P/E", field: "pe_ratio", render: (s) => fmt(s.pe_ratio, 1, "x") },
  { label: "P/E 3Y", field: "pe_3y_avg", render: (s) => fmt(s.pe_3y_avg, 1, "x") },
  { label: "PEG", field: "peg_ratio", render: (s) => fmt(s.peg_ratio, 1) },
  { label: "Div %", field: "dividend_yield", render: (s) => fmt(s.dividend_yield, 1, "%") },
  { label: "Margin", field: "profit_margin", render: (s) => fmt(s.profit_margin, 1, "%") },
  { label: "ROIC", field: "roic", render: (s) => fmt(s.roic, 1, "%") },
  { label: "ROIC 5Y", field: "roic_5y_avg", render: (s) => fmt(s.roic_5y_avg, 1, "%") },
  { label: "ROE", field: "roe", render: (s) => fmt(s.roe, 1, "%") },
  { label: "ROC 3Y", field: "roc_3y_avg", render: (s) => fmt(s.roc_3y_avg, 1, "%") },
  { label: "EPS Gr. 3Y", field: "earnings_growth_3y", render: (s) => fmtChange(s.earnings_growth_3y) },
  { label: "EBIT YoY", field: "ebit_growth_yoy", render: (s) => fmtChange(s.ebit_growth_yoy) },
  { label: "FCF/Sh 1Y", field: "fcf_per_share_growth_1y", render: (s) => fmtChange(s.fcf_per_share_growth_1y) },
  { label: "Eq. Gr. 1Y", field: "equity_growth_1y", render: (s) => fmtChange(s.equity_growth_1y) },
  { label: "Eq. Gr. 3Y", field: "equity_growth_3y", render: (s) => fmtChange(s.equity_growth_3y) },
  { label: "Cash/Sh", field: "cash_per_share", render: (s) => fmt(s.cash_per_share, 2) },
  { label: "ND/EBITDA", field: "net_debt_ebitda", render: (s) => fmt(s.net_debt_ebitda, 1, "x") },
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
