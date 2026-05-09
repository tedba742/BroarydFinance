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

// Cross-Asset Correlations
export interface CorrelationDivergence {
  pair: string;
  correlation_30d: number;
  correlation_90d: number | null;
  normal: number;
  deviation: number;
  severity: "HIGH" | "MEDIUM" | "REGIME_SHIFT";
  direction: string;
  interpretation: string;
}

export interface CorrelationRegime {
  regime: string;
  description: string;
  high_divergences: number;
  regime_shifts: number;
}

export interface CorrelationData {
  assets: string[];
  categories: Record<string, string[]>;
  matrix_30d: Record<string, Record<string, number | null>>;
  matrix_90d: Record<string, Record<string, number | null>>;
  divergences: CorrelationDivergence[];
  regime: CorrelationRegime;
  error?: string;
}

export function useCorrelations() {
  return useQuery<CorrelationData>({
    queryKey: ["correlations"],
    queryFn: () => apiFetch<CorrelationData>("/api/correlations"),
  });
}

// Leading Economic Indicators
export interface LeadingIndicatorEntry {
  value: number | null;
  yoy_pct?: number | null;
  mom_pct?: number | null;
  prev_month?: number | null;
  signal: string;
  unit: string;
  description: string;
  history: { date: string; value: number }[];
}

export interface LeadingIndicatorsData {
  building_permits: LeadingIndicatorEntry;
  manufacturing_hours: LeadingIndicatorEntry;
  durable_goods_orders: LeadingIndicatorEntry;
  financial_conditions: LeadingIndicatorEntry;
  retail_sales: LeadingIndicatorEntry;
  error?: string;
}

export function useLeadingIndicators() {
  return useQuery<LeadingIndicatorsData>({
    queryKey: ["leading-indicators"],
    queryFn: () => apiFetch<LeadingIndicatorsData>("/api/leading-indicators"),
  });
}

// Capital Flow Model
export interface ClassPerformance {
  performance: number | null;
  direction: "UP" | "DOWN" | "FLAT";
  n_assets: number;
}

export interface FlowRegime {
  regime: string;
  description: string;
  period: string;
}

export interface RegionFlow {
  region: string;
  performance: number;
  vs_global: number;
  direction: "INFLOW" | "OUTFLOW" | "NEUTRAL";
  assets: string[];
}

export interface CommodityBreakdown {
  sub_class: string;
  performance: number;
  direction: "UP" | "DOWN" | "FLAT";
}

export interface WeeklyFlow {
  week: number;
  equities: number | null;
  bonds: number | null;
  commodities: number | null;
  usd: number | null;
}

export interface CapitalFlowData {
  regime: FlowRegime;
  regimes: Record<string, FlowRegime>;
  class_performance: Record<string, Record<string, ClassPerformance>>;
  weekly_flows: WeeklyFlow[];
  regions_1m: RegionFlow[];
  regions_3m: RegionFlow[];
  commodity_breakdown: CommodityBreakdown[];
  error?: string;
}

export function useCapitalFlows() {
  return useQuery<CapitalFlowData>({
    queryKey: ["capital-flows"],
    queryFn: () => apiFetch<CapitalFlowData>("/api/capital-flows"),
  });
}

// Cycle Analysis
export interface CycleInfo {
  period_days: number;
  period_weeks: number;
  amplitude: number;
  current_phase: "RISING" | "PEAKING" | "DECLINING" | "BOTTOMING";
  cycle_value: number;
  days_to_turn?: number;
  next_turn?: "PEAK" | "TROUGH";
}

export interface AssetCycles {
  asset: string;
  label: string;
  data_points: number;
  cycles: CycleInfo[];
  primary_phase: string;
  primary_period_weeks: number;
  days_to_turn?: number;
  next_turn?: string;
}

export interface CycleData {
  assets: AssetCycles[];
  alignment: string;
  alignment_description: string;
  rising_count: number;
  declining_count: number;
  total_assets: number;
  error?: string;
}

export function useCycles() {
  return useQuery<CycleData>({
    queryKey: ["cycles"],
    queryFn: () => apiFetch<CycleData>("/api/cycles"),
  });
}

// Munger Quality Spread (BAA-AAA)
export interface QualitySpreadData {
  spread: number | null;
  baa_yield: number | null;
  aaa_yield: number | null;
  signal: string;
  description: string;
  change_1m: number | null;
  change_3m: number | null;
  change_1y: number | null;
  mean_10y: number | null;
  percentile: number | null;
  history: { date: string; value: number }[];
}

export function useQualitySpread() {
  return useQuery<QualitySpreadData>({
    queryKey: ["quality-spread"],
    queryFn: () => apiFetch<QualitySpreadData>("/api/quality-spread"),
  });
}

// Druckenmiller Net Liquidity (Fed BS - TGA - RRP)
export interface NetLiquidityData {
  net_liquidity_t: number | null;
  fed_bs_t: number | null;
  tga_t: number | null;
  rrp_t: number | null;
  signal: string;
  description: string;
  change_1m_t: number | null;
  change_3m_t: number | null;
  change_1y_t: number | null;
  peak_t: number | null;
  peak_date: string | null;
  from_peak_pct: number | null;
  history: { date: string; value: number }[];
}

export function useNetLiquidity() {
  return useQuery<NetLiquidityData>({
    queryKey: ["net-liquidity"],
    queryFn: () => apiFetch<NetLiquidityData>("/api/net-liquidity"),
  });
}

// Recession Watch
export interface RecessionIndicator {
  name: string;
  value?: number | null;
  date?: string | null;
  signal: string;
  description: string;
  threshold?: number;
  change_1m?: number | null;
  change_3m?: number | null;
  change_1y?: number | null;
  change_6m_pct?: number | null;
  yoy_pct?: number | null;
  ci_tightening?: number | null;
  cc_tightening?: number | null;
  cc_delinquency?: number | null;
  mtg_delinquency?: number | null;
  history?: { date: string; value: number }[];
  ci_history?: { date: string; value: number }[];
  cc_history?: { date: string; value: number }[];
  mtg_history?: { date: string; value: number }[];
}

export interface RecessionWatchData {
  signal: string;
  description: string;
  score: number;
  indicators: {
    sahm: RecessionIndicator;
    yield_curve_10y3m: RecessionIndicator;
    bank_lending: RecessionIndicator;
    delinquencies: RecessionIndicator;
    profit_margins: RecessionIndicator;
    forward_inflation: RecessionIndicator;
    term_premium: RecessionIndicator;
    lei: RecessionIndicator;
    temp_employment: RecessionIndicator;
    quit_rate: RecessionIndicator;
    continuing_claims: RecessionIndicator;
    inventory_sales: RecessionIndicator;
  };
}

export function useRecessionWatch() {
  return useQuery<RecessionWatchData>({
    queryKey: ["recession-watch"],
    queryFn: () => apiFetch<RecessionWatchData>("/api/recession-watch"),
  });
}

// Commodity Shortage Monitor
export interface ShortageComm {
  price: number | null;
  change_1d: number | null;
  change_1w: number | null;
  change_1m: number | null;
  change_3m: number | null;
  volatility: number | null;
  trend_slope: number | null;
  signal: string;
  history: { date: string; value: number }[];
}

export interface CommodityShortageData {
  commodities: Record<string, ShortageComm>;
  copper_gold_ratio: { ratio: number | null; signal: string; copper_price: number | null; gold_price: number | null };
  baltic_dry: { value: number | null; signal: string; change_1m: number | null; history: { date: string; value: number }[] } | null;
  crb_index: { value: number | null; signal: string; change_1m: number | null; change_3m: number | null; history: { date: string; value: number }[] } | null;
  shortage_score: number;
  shortage_signal: string;
  description: string;
}

export function useCommodityShortage() {
  return useQuery<CommodityShortageData>({
    queryKey: ["commodity-shortage"],
    queryFn: () => apiFetch<CommodityShortageData>("/api/commodity-shortage"),
  });
}

// EU / Global Economic Sentiment (OECD CLI + ZEW)
export interface CLIEntry {
  cli: number | null;
  cli_prev: number | null;
  trend: string;
  history: { date: string; value: number }[];
}

export interface EUSentimentData {
  indicators: Record<string, CLIEntry>;
  zew_eurozone: { value: number | null; prev: number | null; signal: string; history: { date: string; value: number }[] } | null;
  aggregate_signal: string;
  description: string;
}

export function useEUSentiment() {
  return useQuery<EUSentimentData>({
    queryKey: ["eu-sentiment"],
    queryFn: () => apiFetch<EUSentimentData>("/api/eu-sentiment"),
  });
}

// Nordic Macro (Sweden + Norway)
export interface NordicIndicator {
  value: number | null;
  yoy_pct?: number | null;
  signal: string;
  history?: { date: string; value: number }[];
}

export interface NordicMacroData {
  sweden: Record<string, NordicIndicator>;
  norway: Record<string, NordicIndicator>;
  nordic_outlook: string;
  description: string;
}

export function useNordicMacro() {
  return useQuery<NordicMacroData>({
    queryKey: ["nordic-macro"],
    queryFn: () => apiFetch<NordicMacroData>("/api/nordic-macro"),
  });
}

// Housing Starts
export interface HousingEntry {
  value: number | null;
  yoy_pct: number | null;
  mom_pct?: number | null;
  signal: string;
  description?: string;
  history: { date: string; value: number }[];
}

export interface HousingStartsData {
  housing_starts: HousingEntry;
  single_family: HousingEntry;
  starts_to_permits_ratio: number | null;
  description: string;
}

export function useHousingStarts() {
  return useQuery<HousingStartsData>({
    queryKey: ["housing-starts"],
    queryFn: () => apiFetch<HousingStartsData>("/api/housing-starts"),
  });
}

// Money Velocity (M2V)
export interface MoneyVelocityData {
  velocity: number | null;
  prev_quarter: number | null;
  change_qoq: number | null;
  change_yoy: number | null;
  signal: string;
  trend: string;
  description: string;
  history: { date: string; value: number }[];
  m2_growth_adjusted: string;
}

export function useMoneyVelocity() {
  return useQuery<MoneyVelocityData>({
    queryKey: ["money-velocity"],
    queryFn: () => apiFetch<MoneyVelocityData>("/api/money-velocity"),
  });
}

// Financial Conditions (NFCI + STLFSI2)
export interface NFCIEntry {
  value: number | null;
  date: string | null;
  signal: string;
  change_1m: number | null;
  change_3m: number | null;
  change_1y: number | null;
  history: { date: string; value: number }[];
}

export interface STLFSIEntry {
  value: number | null;
  date: string | null;
  signal: string;
  history: { date: string; value: number }[];
}

export interface FinancialConditionsData {
  nfci: NFCIEntry;
  sub_indices: { credit: number | null; risk: number | null; leverage: number | null };
  stlfsi: STLFSIEntry;
  description: string;
}

export function useFinancialConditions() {
  return useQuery<FinancialConditionsData>({
    queryKey: ["financial-conditions"],
    queryFn: () => apiFetch<FinancialConditionsData>("/api/financial-conditions"),
  });
}

// VIX Term Structure
export interface VIXCurvePoint {
  tenor: string;
  value: number | null;
}

export interface VIXTermStructureData {
  spot: number | null;
  vix_9d: number | null;
  vix_3m: number | null;
  vix_6m: number | null;
  vix_1y: number | null;
  ratio_spot_3m: number | null;
  structure: string;
  percentile: number | null;
  curve: VIXCurvePoint[];
  spot_history: number[];
  description: string;
}

export function useVIXTermStructure() {
  return useQuery<VIXTermStructureData>({
    queryKey: ["vix-term-structure"],
    queryFn: () => apiFetch<VIXTermStructureData>("/api/vix-term-structure"),
  });
}

// Credit Excess (CCC-BB)
export interface CreditExcessData {
  ccc_spread: number | null;
  b_spread: number | null;
  bb_spread: number | null;
  hy_total_spread: number | null;
  ccc_bb_differential: number | null;
  percentile: number | null;
  signal: string;
  date: string | null;
  ccc_history: { date: string; value: number }[];
  diff_history: { date: string; value: number }[];
  description: string;
}

export function useCreditExcess() {
  return useQuery<CreditExcessData>({
    queryKey: ["credit-excess"],
    queryFn: () => apiFetch<CreditExcessData>("/api/credit-excess"),
  });
}

// Market Temperature (Howard Marks composite)
export interface TempComponent {
  name: string;
  score: number;
  reason: string;
  value: number | null;
}

export interface MarketTemperatureData {
  score: number;
  max_score: number;
  min_score: number;
  temperature: string;
  description: string;
  components: TempComponent[];
  n_components: number;
}

export function useMarketTemperature() {
  return useQuery<MarketTemperatureData>({
    queryKey: ["market-temperature"],
    queryFn: () => apiFetch<MarketTemperatureData>("/api/market-temperature"),
  });
}

// Oil Futures Curve
export interface OilFuturesContract {
  label: string;
  ticker: string;
  price: number | null;
}

export interface OilFuturesCurve {
  contracts: OilFuturesContract[];
  front_price: number | null;
  structure: string;
  spread: number | null;
  spread_pct: number | null;
}

export interface OilFuturesData {
  wti: OilFuturesCurve;
  brent: OilFuturesCurve;
  wti_brent_spread: number | null;
  description: string;
}

export function useOilFutures() {
  return useQuery<OilFuturesData>({
    queryKey: ["oil-futures"],
    queryFn: () => apiFetch<OilFuturesData>("/api/oil-futures"),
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

// Quant factor scores
export interface QuantScores {
  value_score: number;
  quality_score: number;
  momentum_score: number;
  growth_score: number;
  risk_score: number;
  composite_score: number;
  universe_size: number;
  universe_mean_composite: number;
}

export interface PortfolioRisk {
  num_stocks: number;
  avg_composite: number;
  factor_exposures: {
    value: number;
    quality: number;
    momentum: number;
    growth: number;
    risk: number;
  };
  factor_diversification: number;
  factor_tilts: string[];
  signals: {
    value_spread: number;
    quality_spread: number;
    momentum_spread: number;
  };
}

// Price & Risk Statistics
export interface PriceStats {
  current_price: number;
  total_return_pct: number;
  annualized_volatility: number | null;
  max_drawdown_pct: number;
  high_52w: number;
  low_52w: number;
  pct_from_52w_high: number;
  data_points: number;
  period?: string;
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
  economic_profit?: string;
  alternative_data_insights?: string;
  management_tone?: string;
  insider_activity?: string;
  analyst_consensus?: string;
  competitive_moat?: string;
  catalyst_timeline?: string;
  cross_source_contradictions?: string;
  peer_relative?: string;
  verdict?: "BUY" | "HOLD" | "AVOID" | string;
  conviction?: "LOW" | "MEDIUM" | "HIGH" | string;
  verdict_reasoning?: string;
  regime_tag?: string;
  quant_scores?: QuantScores;
  price_stats?: PriceStats;
  edgar_filings?: EdgarFilingsAttached;
  sources?: string[];
  valuation_math?: ValuationMath;
  peers?: PeerCompany[];
  raw_analysis?: string;
  parse_error?: boolean;
  _critique?: {
    unsupported_claims?: string[];
    math_errors?: string[];
    revised?: boolean;
  };
}

export interface ValuationMathScenario {
  eps: number;
  pe: number;
  fair_value: number;
  return_pct: number;
}

export interface ValuationMath {
  available?: boolean;
  eps_ttm?: number;
  reverse_dcf_implied_growth_pct?: number;
  reverse_dcf_required_return_pct?: number;
  scenarios?: {
    bear?: ValuationMathScenario;
    base?: ValuationMathScenario;
    bull?: ValuationMathScenario;
  };
  probabilities?: { bear: number; base: number; bull: number };
  expected_value?: number;
  expected_return_pct?: number;
  margin_of_safety_vs_base_pct?: number;
}

export interface PeerCompany {
  id?: string;
  name?: string;
  pe_ratio?: number | null;
  pe_3y_avg?: number | null;
  roic?: number | null;
  roic_5y_avg?: number | null;
  earnings_growth_3y?: number | null;
  net_debt_ebitda?: number | null;
  dividend_yield?: number | null;
}

// EDGAR filing analysis
export interface EdgarFilingSummary {
  form: string;
  date: string;
  url: string;
  summary: string;
  text_length: number;
}

export interface EdgarAnalysisData {
  company: string;
  cik: string | null;
  filing_count: { "10-K": number; "10-Q": number };
  filings: EdgarFilingSummary[];
  trend_analysis: string;
  error: string | null;
}

export interface EdgarFilingsAttached {
  filing_count: { "10-K": number; "10-Q": number };
  filings: { form: string; date: string; url: string }[];
  trend_analysis: string;
}

// Saved EDGAR analyses
export interface SavedEdgarEntry {
  company: string;
  saved_at: string;
  filing_count: { "10-K": number; "10-Q": number };
  has_trend: boolean;
  num_filings: number;
}

export interface MacroAlignedData {
  analysis: string | null;
  companies_used: string[];
  macro_regime?: string | null;
  error: string | null;
  model?: string;
  date?: string;
}

export interface StockAnalysisData {
  stocks: StockAnalysisResult[];
  portfolio_risk?: PortfolioRisk;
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
