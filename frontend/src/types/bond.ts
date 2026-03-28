export interface BondDataPoint {
  date: string;
  yield: number;
}

export interface BondSeries {
  country: string;
  tenor: string;
  current_yield: number | null;
  yield_1y_ago: number | null;
  change_1d: number | null;
  change_1w: number | null;
  change_1m: number | null;
  change_3m: number | null;
  change_1y: number | null;
  history: BondDataPoint[];
  source: "FRED" | "ECB" | "YFINANCE" | "TREASURY" | "RIKSBANK" | "STATIC";
  series_id: string;
  stale: boolean;
}

export interface BondsResponse {
  bonds: BondSeries[];
  as_of: string;
}

export interface YieldCurvePoint {
  tenor: string;
  tenor_months: number;
  yield: number | null;
}

export interface YieldCurveResponse {
  country: string;
  curve: YieldCurvePoint[];
  spread_2y_10y: number | null;
}
