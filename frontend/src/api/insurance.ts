import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, BASE } from "./queryClient";

export interface InsuranceCompany {
  name: string;
  ticker: string;
  exchange: string;
  country: string;
  type: string;
  subtype?: string;
  combined_ratio_latest?: number | null;
  combined_ratio_adjusted?: number | null;
  combined_ratio_period?: string | null;
  roe_latest?: number | null;
  edgar_eligible?: boolean;
  edgar_secondary_ticker?: string;
  notes?: string;
  last_refreshed_at?: string;
  last_refresh_confidence?: "HIGH" | "MEDIUM" | "LOW" | "NONE";
  last_refresh_sources?: string[];
}

export interface InsuranceUniverse {
  companies: InsuranceCompany[];
}

export interface InsuranceLeaderboardEntry {
  name: string;
  ticker: string;
  country: string;
  type: string;
  subtype?: string;
  combined_ratio: number;
  roe?: number | null;
  notes?: string;
}

export interface InsuranceSectorDashboard {
  as_of: string;
  n_companies: number;
  avg_combined_ratio: number | null;
  median_combined_ratio: number | null;
  best_combined_ratio: number | null;
  worst_combined_ratio: number | null;
  cycle_signal: "HARD" | "FIRM" | "TRANSITIONAL" | "SOFT" | "UNKNOWN";
  cycle_description: string;
  by_type: Record<string, { avg_cr: number; n: number }>;
  leaderboard: InsuranceLeaderboardEntry[];
  error?: string;
}

export interface InsuranceMacroContext {
  regime?: string;
  vix?: number | null;
  hy_spread?: number | null;
  yield_curve_2y10y?: number | null;
  ust_2y?: number | null;
  ust_10y?: number | null;
  ust_30y?: number | null;
  insurance_tilts?: string[];
  error?: string;
}

export interface InsuranceChecklistItem {
  metric: string;
  target: string;
  why: string;
}

export interface InsuranceChecklistCategory {
  title: string;
  items: InsuranceChecklistItem[];
}

export interface InsuranceChecklist {
  _intro: string;
  categories: InsuranceChecklistCategory[];
}

export interface InsuranceAnalysis {
  company: string;
  thesis_summary?: string;
  underwriting_quality?: string;
  combined_ratio_analysis?: string;
  reserve_development?: string;
  growth_quality?: string;
  capital_compounding?: string;
  investment_portfolio?: string;
  float_economics?: string;
  cycle_positioning?: string;
  macro_sensitivity?: string;
  competitive_moat?: string;
  management_quality?: string;
  key_risks?: string[];
  valuation?: string;
  verdict?: "BUY" | "HOLD" | "AVOID" | string;
  conviction?: "LOW" | "MEDIUM" | "HIGH" | string;
  verdict_reasoning?: string;
  raw?: string;
  parse_error?: boolean;
}

export interface InsuranceAnalysisResult {
  company: InsuranceCompany;
  analysis?: InsuranceAnalysis | null;
  macro_context?: InsuranceMacroContext;
  edgar_used?: boolean;
  edgar_filings?: {
    filing_count?: Record<string, number>;
    filings?: { form: string; date: string; url?: string }[];
    trend_analysis?: string;
  } | null;
  research_sources?: string[];
  model?: string;
  date?: string;
  error?: string;
}

export const useInsuranceUniverse = () =>
  useQuery({
    queryKey: ["insurance", "universe"],
    queryFn: () => apiFetch<InsuranceUniverse>("/api/insurance/universe"),
  });

export const useInsuranceSector = () =>
  useQuery({
    queryKey: ["insurance", "sector"],
    queryFn: () => apiFetch<InsuranceSectorDashboard>("/api/insurance/sector"),
  });

export const useInsuranceMacro = () =>
  useQuery({
    queryKey: ["insurance", "macro"],
    queryFn: () => apiFetch<InsuranceMacroContext>("/api/insurance/macro"),
  });

export const useInsuranceChecklist = () =>
  useQuery({
    queryKey: ["insurance", "checklist"],
    queryFn: () => apiFetch<InsuranceChecklist>("/api/insurance/checklist"),
  });

export const useAnalyzeInsuranceCompany = () =>
  useMutation({
    mutationFn: async (ticker: string): Promise<InsuranceAnalysisResult> => {
      const res = await fetch(`${BASE}/api/insurance/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ticker }),
      });
      if (!res.ok) throw new Error(`Analyze failed (${res.status})`);
      return res.json();
    },
  });

export interface RefreshResult {
  ok: boolean;
  ticker: string;
  company?: string;
  before?: Record<string, unknown> | null;
  after?: Record<string, unknown> | null;
  sources?: string[];
  confidence?: "HIGH" | "MEDIUM" | "LOW" | "NONE";
  error?: string;
}

export interface RefreshAllResult {
  results: RefreshResult[];
  n_ok: number;
  n_failed: number;
  date: string;
}

export const useRefreshCompany = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (ticker: string): Promise<RefreshResult> => {
      const res = await fetch(`${BASE}/api/insurance/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ticker }),
      });
      if (!res.ok) throw new Error(`Refresh failed (${res.status})`);
      return res.json();
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: ["insurance", "universe"] });
      qc.invalidateQueries({ queryKey: ["insurance", "sector"] });
    },
  });
};

export const useRefreshAll = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (): Promise<RefreshAllResult> => {
      const res = await fetch(`${BASE}/api/insurance/refresh-all`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      });
      if (!res.ok) throw new Error(`Refresh-all failed (${res.status})`);
      return res.json();
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: ["insurance", "universe"] });
      qc.invalidateQueries({ queryKey: ["insurance", "sector"] });
    },
  });
};
