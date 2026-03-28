export type ERPSignal = "GREEN" | "LIGHT_GREEN" | "AMBER" | "RED" | "UNKNOWN";

export interface ERPDataPoint {
  country: string;
  index_name: string;
  pe_ratio: number | null;
  earnings_yield: number | null;
  bond_yield_10y: number | null;
  erp: number | null;
  historical_avg_erp: number;
  signal: ERPSignal;
  tina_active: boolean;
  duration_warning: boolean;
}

export interface ERPResponse {
  erp_data: ERPDataPoint[];
  as_of: string;
}
