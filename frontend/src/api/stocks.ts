import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { apiFetch } from "./queryClient";

export interface StockSummary {
  id: string;
  name: string;
  price: number | null;
  ma_200d: number | null;
  pe_ratio: number | null;
  pe_3y_avg: number | null;
  peg_ratio: number | null;
  dividend_yield: number | null;
  profit_margin: number | null;
  roic: number | null;
  roic_5y_avg: number | null;
  roe: number | null;
  roc_3y_avg: number | null;
  equity_growth_1y: number | null;
  equity_growth_3y: number | null;
  ebit_growth_yoy: number | null;
  earnings_growth_3y: number | null;
  fcf_per_share_growth_1y: number | null;
  cash_per_share: number | null;
  net_debt_ebitda: number | null;
  share_change_3y: number | null;
  ep_spread_5y: number | null;
  ep_spread_current: number | null;
  ep_sustainability: number | null;
  ep_quadrant: string | null;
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
  peg_min?: number;
  div_min?: number;
  margin_min?: number;
  roic_min?: number;
  roe_min?: number;
  net_debt_ebitda_max?: number;
  share_change_max?: number;
  pe_below_3y_avg?: boolean;
  ep_spread_min?: number;
  value_creators_only?: boolean;
  ep_quadrant?: string;
  sort_by?: string;
  sort_dir?: string;
  page?: number;
  per_page?: number;
}

export function useStocks(filters: StockFilters = {}) {
  const params = new URLSearchParams();
  for (const [key, val] of Object.entries(filters)) {
    if (val !== undefined && val !== "" && val !== null && val !== false) {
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
