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
          <span>ROIC min %</span>
          <input type="number" step="1" value={filters.roic_min ?? ""} onChange={(e) => set("roic_min", e.target.value)} />
        </label>
        <label>
          <span>ROE min %</span>
          <input type="number" step="1" value={filters.roe_min ?? ""} onChange={(e) => set("roe_min", e.target.value)} />
        </label>
        <label>
          <span>ND/EBITDA max</span>
          <input type="number" step="0.5" value={filters.net_debt_ebitda_max ?? ""} onChange={(e) => set("net_debt_ebitda_max", e.target.value)} />
        </label>
        <label>
          <span>Shares 3Y max %</span>
          <input type="number" step="1" value={filters.share_change_max ?? ""} onChange={(e) => set("share_change_max", e.target.value)} />
        </label>
        <label>
          <span>EP 5Y spread min (pp)</span>
          <input type="number" step="1" value={filters.ep_spread_min ?? ""} onChange={(e) => set("ep_spread_min", e.target.value)} />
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
        <label className="stock-filters__checkbox">
          <input
            type="checkbox"
            checked={filters.value_creators_only ?? false}
            onChange={(e) => onChange({ ...filters, value_creators_only: e.target.checked || undefined, page: 1 })}
          />
          <span>Value creators only (ROIC &gt; WACC)</span>
        </label>
        <label className="stock-filters__checkbox">
          <span>Quadrant</span>
          <select
            value={filters.ep_quadrant ?? ""}
            onChange={(e) => onChange({ ...filters, ep_quadrant: e.target.value || undefined, page: 1 })}
          >
            <option value="">Any</option>
            <option value="compounder">Compounder</option>
            <option value="cash_cow">Cash Cow</option>
            <option value="neutral">Neutral</option>
            <option value="value_destroyer">Value Destroyer</option>
            <option value="dead_money">Dead Money</option>
          </select>
        </label>
      </div>
      <div className="stock-filters__info">
        {total.toLocaleString()} companies
      </div>
    </div>
  );
}
