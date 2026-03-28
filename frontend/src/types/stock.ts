export interface OHLCVPoint {
  date: string;
  open: number | null;
  high: number | null;
  low: number | null;
  close: number | null;
  volume: number | null;
}

export interface StockData {
  ticker: string;
  name: string | null;
  price: number | null;
  currency: string | null;
  change_pct: number | null;
  pe_ratio: number | null;
  pe_3y_avg: number | null;
  eps_ttm: number | null;
  sector: string | null;
  country: string | null;
  market_cap_bn: number | null;
  dividend_yield: number | null;
  peg_ratio: number | null;
  profit_margin: number | null;
  earnings_growth_1y: number | null;
  price_change_3m: number | null;
  price_change_1y: number | null;
  relevant_bond_yield: number | null;
  price_history: OHLCVPoint[];
}
