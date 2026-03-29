import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useStocks, type StockFilters as Filters } from "../api/stocks";
import StockTable from "../components/stocks/StockTable";
import StockFilters from "../components/stocks/StockFilters";
import SectionHeader from "../components/shared/SectionHeader";
import LoadingSpinner from "../components/shared/LoadingSpinner";
import ErrorBanner from "../components/shared/ErrorBanner";
import "./Page.css";

export default function StockPage() {
  const navigate = useNavigate();
  const [filters, setFilters] = useState<Filters>({
    sort_by: "market_cap_bn",
    sort_dir: "desc",
    page: 1,
    per_page: 50,
  });
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());

  const stocks = useStocks(filters);
  const data = stocks.data;
  const totalPages = data ? Math.ceil(data.total / data.per_page) : 0;

  const handleSort = (field: string) => {
    setFilters((f) => ({
      ...f,
      sort_by: field,
      sort_dir: f.sort_by === field && f.sort_dir === "desc" ? "asc" : "desc",
      page: 1,
    }));
  };

  const handleToggleSelect = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleAnalyze = () => {
    navigate("/analysis", { state: { stockIds: Array.from(selectedIds) } });
  };

  return (
    <div className="page">
      <SectionHeader
        title="Stock Screener"
        subtitle="All companies from Börsdata. Filter by fundamentals, sort by any column. Select stocks for AI analysis."
      />

      <section className="page__section">
        <StockFilters
          filters={filters}
          onChange={setFilters}
          total={data?.total ?? 0}
        />

        {selectedIds.size > 0 && (
          <div className="stock-selection-bar">
            <span>{selectedIds.size} stock{selectedIds.size > 1 ? "s" : ""} selected</span>
            <button className="stock-selection-bar__btn" onClick={handleAnalyze}>
              Analyze Selected
            </button>
            <button
              className="stock-selection-bar__clear"
              onClick={() => setSelectedIds(new Set())}
            >
              Clear
            </button>
          </div>
        )}

        {stocks.isLoading && !data && <LoadingSpinner />}
        {stocks.error && <ErrorBanner message="Failed to load stock data." />}

        {data && data.stocks.length > 0 && (
          <>
            <StockTable
              stocks={data.stocks}
              sortBy={filters.sort_by ?? "market_cap_bn"}
              sortDir={filters.sort_dir ?? "desc"}
              onSort={handleSort}
              selectedIds={selectedIds}
              onToggleSelect={handleToggleSelect}
            />
            {totalPages > 1 && (
              <div className="stock-pagination">
                <button
                  disabled={data.page <= 1}
                  onClick={() => setFilters((f) => ({ ...f, page: (f.page ?? 1) - 1 }))}
                >
                  Prev
                </button>
                <span>
                  Page {data.page} of {totalPages}
                </span>
                <button
                  disabled={data.page >= totalPages}
                  onClick={() => setFilters((f) => ({ ...f, page: (f.page ?? 1) + 1 }))}
                >
                  Next
                </button>
              </div>
            )}
          </>
        )}

        {data && data.stocks.length === 0 && data.total === 0 && (
          <p className="page__empty">No companies match the filters.</p>
        )}
      </section>
    </div>
  );
}
