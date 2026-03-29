import type { StockFilters as Filters } from "../../api/stocks";
import "./StockFilters.css";

interface Props {
  filters: Filters;
  onChange: (f: Filters) => void;
  total: number;
}

export default function StockFilters({ filters, onChange, total }: Props) {
  const set = (key: keyof Filters, val: string) => {
    const num = val === "" ? undefined : Number(val);
    if (key === "search") {
      onChange({ ...filters, [key]: val, page: 1 });
    } else {
      onChange({ ...filters, [key]: isNaN(num as number) ? undefined : num, page: 1 });
    }
  };

  return (
    <div className="stock-filters">
      <input
        className="stock-filters__search"
        type="text"
        placeholder="Search company..."
        value={filters.search ?? ""}
        onChange={(e) => set("search", e.target.value)}
      />
      <div className="stock-filters__fields">
        <label>
          <span>P/E min</span>
          <input type="number" step="1" value={filters.pe_min ?? ""} onChange={(e) => set("pe_min", e.target.value)} />
        </label>
        <label>
          <span>P/E max</span>
          <input type="number" step="1" value={filters.pe_max ?? ""} onChange={(e) => set("pe_max", e.target.value)} />
        </label>
        <label>
          <span>PEG min</span>
          <input type="number" step="0.1" value={filters.peg_min ?? ""} onChange={(e) => set("peg_min", e.target.value)} />
        </label>
        <label>
          <span>PEG max</span>
          <input type="number" step="0.1" value={filters.peg_max ?? ""} onChange={(e) => set("peg_max", e.target.value)} />
        </label>
        <label>
          <span>Div % min</span>
          <input type="number" step="0.5" value={filters.div_min ?? ""} onChange={(e) => set("div_min", e.target.value)} />
        </label>
        <label>
          <span>Margin min</span>
          <input type="number" step="1" value={filters.margin_min ?? ""} onChange={(e) => set("margin_min", e.target.value)} />
        </label>
        <label>
          <span>Mkt Cap min (B)</span>
          <input type="number" step="1" value={filters.market_cap_min ?? ""} onChange={(e) => set("market_cap_min", e.target.value)} />
        </label>
        <label>
          <span>Shares 3Y max %</span>
          <input type="number" step="1" value={filters.share_change_max ?? ""} onChange={(e) => set("share_change_max", e.target.value)} />
        </label>
      </div>
      <div className="stock-filters__toggles">
        <label className="stock-filters__checkbox">
          <input
            type="checkbox"
            checked={filters.pe_below_3y_avg ?? false}
            onChange={(e) => onChange({ ...filters, pe_below_3y_avg: e.target.checked || undefined, page: 1 })}
          />
          <span>P/E below 3Y avg</span>
        </label>
      </div>
      <div className="stock-filters__info">
        {total.toLocaleString()} companies
      </div>
    </div>
  );
}
