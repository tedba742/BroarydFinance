import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "./queryClient";

export interface BuffettData {
  ratio: number | null;
  signal: string;
  wilshire_level: number | null;
  market_cap_t: number | null;
  gdp_t: number | null;
  description: string;
}

export interface CurrencyData {
  pair: string;
  flag: string;
  rate: number | null;
  change_1d: number | null;
  change_1w: number | null;
  change_1m: number | null;
}

export interface RegimeData {
  regime: string;
  regime_description: string;
  vix: number | null;
  vix_signal: string;
  vix_history: number[];
  hy_spread: number | null;
  hy_signal: string;
  yield_spread: number | null;
  yield_spread_signal: string;
  us_2y: number | null;
  us_10y: number | null;
}

export interface CapeData {
  ratio: number | null;
  signal: string;
  mean: number;
  description: string;
}

export interface MarginDebtData {
  level_bn: number | null;
  yoy_change_pct: number | null;
  qoq_change_pct: number | null;
  latest_date: string | null;
  signal: string;
  description: string;
}

export interface FedFundsData {
  rate: number | null;
  trend: string;
  history: number[];
  description: string;
}

export interface CentralBankMilestone {
  year: number;
  value_t: number;
}

export interface CentralBankEntry {
  current_t: number | null;
  peak_t: number | null;
  peak_date: string | null;
  from_peak_pct: number | null;
  change_1y_pct: number | null;
  change_3y_pct: number | null;
  history: { date: string; value: number }[];
  milestones: CentralBankMilestone[];
  label: string;
  currency: string;
}

export interface CentralBankData {
  fed: CentralBankEntry;
  ecb: CentralBankEntry;
}

export interface OilInfo {
  price: number | null;
  change_1d: number | null;
  change_1w: number | null;
  change_1m: number | null;
}

export interface CommodityData {
  copper_gold_ratio: number | null;
  cg_signal: string;
  copper_price: number | null;
  gold_price: number | null;
  wti: OilInfo;
  brent: OilInfo;
}

export function useBuffett() {
  return useQuery<BuffettData>({
    queryKey: ["buffett"],
    queryFn: () => apiFetch<BuffettData>("/api/buffett"),
  });
}

export function useCurrencies() {
  return useQuery<{ currencies: CurrencyData[] }>({
    queryKey: ["currencies"],
    queryFn: () => apiFetch<{ currencies: CurrencyData[] }>("/api/currencies"),
  });
}

export function useRegime() {
  return useQuery<RegimeData>({
    queryKey: ["regime"],
    queryFn: () => apiFetch<RegimeData>("/api/regime"),
  });
}

export function useCape() {
  return useQuery<CapeData>({
    queryKey: ["cape"],
    queryFn: () => apiFetch<CapeData>("/api/cape"),
  });
}

export function useMarginDebt() {
  return useQuery<MarginDebtData>({
    queryKey: ["margin-debt"],
    queryFn: () => apiFetch<MarginDebtData>("/api/margin-debt"),
  });
}

export function useFedFunds() {
  return useQuery<FedFundsData>({
    queryKey: ["fed-funds"],
    queryFn: () => apiFetch<FedFundsData>("/api/fed-funds"),
  });
}

export function useCentralBanks() {
  return useQuery<CentralBankData>({
    queryKey: ["central-banks"],
    queryFn: () => apiFetch<CentralBankData>("/api/central-banks"),
  });
}

export function useCommodities() {
  return useQuery<CommodityData>({
    queryKey: ["commodities"],
    queryFn: () => apiFetch<CommodityData>("/api/commodities"),
  });
}

// M2 Money Supply
export interface M2Data {
  level_t: number | null;
  yoy_pct: number | null;
  mom_pct: number | null;
  signal: string;
  history: { date: string; value: number }[];
  description: string;
}

export function useM2() {
  return useQuery<M2Data>({
    queryKey: ["m2"],
    queryFn: () => apiFetch<M2Data>("/api/m2"),
  });
}

// DXY Dollar Index
export interface DXYData {
  level: number | null;
  change_1d: number | null;
  change_1w: number | null;
  change_1m: number | null;
  change_3m: number | null;
  signal: string;
  history: number[];
  description: string;
}

export function useDXY() {
  return useQuery<DXYData>({
    queryKey: ["dxy"],
    queryFn: () => apiFetch<DXYData>("/api/dxy"),
  });
}

// Consumer Sentiment + Industrial Production
export interface SentimentEntry {
  value: number | null;
  yoy_pct: number | null;
  signal: string;
  description: string;
  history: { date: string; value: number }[];
}

export interface SentimentData {
  consumer_sentiment: SentimentEntry;
  industrial_production: SentimentEntry;
}

export function useSentiment() {
  return useQuery<SentimentData>({
    queryKey: ["sentiment"],
    queryFn: () => apiFetch<SentimentData>("/api/sentiment"),
  });
}

// Credit Health
export interface CorpDebtData {
  level_t: number | null;
  latest_date: string | null;
  qoq_pct: number | null;
  yoy_pct: number | null;
  change_3y_pct: number | null;
  change_5y_pct: number | null;
  signal: string;
  description: string;
  history: { date: string; value: number }[];
}

export interface HouseholdDebtData {
  value: number | null;
  latest_date: string | null;
  peak: number | null;
  trough: number | null;
  qoq_change: number | null;
  yoy_change: number | null;
  change_3y: number | null;
  change_5y: number | null;
  signal: string;
  description: string;
  history: { date: string; value: number }[];
}

export interface CreditHealthData {
  corporate_debt: CorpDebtData;
  household_debt: HouseholdDebtData;
}

export function useCreditHealth() {
  return useQuery<CreditHealthData>({
    queryKey: ["credit-health"],
    queryFn: () => apiFetch<CreditHealthData>("/api/credit-health"),
  });
}

// Inflation & Real Yields
export interface InflationEntry {
  value: number | null;
  yoy_pct?: number | null;
  signal: string;
  description: string;
  history: { date: string; value: number }[];
}

export interface InflationData {
  cpi: InflationEntry;
  breakeven_5y: InflationEntry;
  real_yield_10y: InflationEntry;
}

export function useInflation() {
  return useQuery<InflationData>({
    queryKey: ["inflation"],
    queryFn: () => apiFetch<InflationData>("/api/inflation"),
  });
}

// Labor Market
export interface LaborEntry {
  value: number | null;
  change_1y?: number | null;
  four_week_avg?: number | null;
  yoy_pct?: number | null;
  signal: string;
  description: string;
  history: { date: string; value: number }[];
}

export interface LaborData {
  unemployment: LaborEntry;
  jobless_claims: LaborEntry;
}

export function useLabor() {
  return useQuery<LaborData>({
    queryKey: ["labor"],
    queryFn: () => apiFetch<LaborData>("/api/labor"),
  });
}

// AI Analysis — Macro
export interface MacroAnalysisData {
  analysis: string | null;
  error: string | null;
  model?: string;
  date?: string;
  snapshot?: string;
}

// AI Analysis — Structured Stock
export interface StockAnalysisResult {
  company_name: string;
  revenue_growth?: string;
  margin_trends?: string;
  bull_case?: string;
  bear_case?: string;
  key_risks?: string[];
  valuation_summary?: string;
  alternative_data_insights?: string;
  management_tone?: string;
  insider_activity?: string;
  analyst_consensus?: string;
  competitive_moat?: string;
  catalyst_timeline?: string;
  cross_source_contradictions?: string;
  verdict?: string;
  conviction?: string;
  verdict_reasoning?: string;
  sources?: string[];
  raw_analysis?: string;
  parse_error?: boolean;
}

export interface StockAnalysisData {
  stocks: StockAnalysisResult[];
  error: string | null;
  model?: string;
  date?: string;
}

// Combined (backward compat)
export interface AnalysisData {
  analysis: string | null;
  stocks?: StockAnalysisResult[];
  error: string | null;
  model?: string;
  date?: string;
  snapshot?: string;
}
