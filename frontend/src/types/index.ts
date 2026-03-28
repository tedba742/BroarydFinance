export interface IndexData {
  name: string;
  ticker: string;
  region: string;
  price: number | null;
  change_pct: number | null;
  change_1w: number | null;
  change_1m: number | null;
  change_ytd: number | null;
  pe_ratio: number | null;
  currency: string;
}

export interface IndicesResponse {
  indices: IndexData[];
  as_of: string;
}
