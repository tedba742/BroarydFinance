import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { apiFetch } from "./queryClient";

export interface StockSummary {
  id: string;
  name: string;
  price: number | null;
  market_cap_bn: number | null;
  pe_ratio: number | null;
  pe_3y_avg: number | null;
  peg_ratio: number | null;
  dividend_yield: number | null;
  profit_margin: number | null;
  earnings_growth_1y: number | null;
  price_change_3m: number | null;
  price_change_1y: number | null;
}

export interface StocksResponse {
  stocks: StockSummary[];
  total: number;
  page: number;
  per_page: number;
}

export interface StockFilters {
  search?: string;
  pe_min?: number;
  pe_max?: number;
  peg_max?: number;
  div_min?: number;
  margin_min?: number;
  market_cap_min?: number;
  sort_by?: string;
  sort_dir?: string;
  page?: number;
  per_page?: number;
}

export function useStocks(filters: StockFilters = {}) {
  const params = new URLSearchParams();
  for (const [key, val] of Object.entries(filters)) {
    if (val !== undefined && val !== "" && val !== null) {
      params.set(key, String(val));
    }
  }
  const qs = params.toString();
  const url = `/api/stocks${qs ? `?${qs}` : ""}`;

  return useQuery<StocksResponse>({
    queryKey: ["stocks", filters],
    queryFn: () => apiFetch<StocksResponse>(url),
    placeholderData: keepPreviousData,
  });
}
