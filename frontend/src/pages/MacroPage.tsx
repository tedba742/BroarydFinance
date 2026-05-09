import {
  useBuffett, useCurrencies, useRegime,
  useCape, useMarginDebt, useFedFunds, useCentralBanks, useCommodities,
  useM2, useDXY, useSentiment, useCreditHealth, useInflation, useLabor,
  useLeadingIndicators, useCorrelations, useCapitalFlows, useCycles,
  useQualitySpread, useNetLiquidity, useRecessionWatch,
  useCommodityShortage, useEUSentiment, useNordicMacro, useHousingStarts, useMoneyVelocity,
  useOilFutures, useFinancialConditions, useVIXTermStructure,
  useCreditExcess, useMarketTemperature,
} from "../api/macro";
import BuffettCard from "../components/macro/BuffettCard";
import CurrencyGrid from "../components/macro/CurrencyGrid";
import RegimePanel from "../components/macro/RegimePanel";
import CapeCard from "../components/macro/CapeCard";
import MarginDebtCard from "../components/macro/MarginDebtCard";
import FedFundsCard from "../components/macro/FedFundsCard";
import CentralBankCard from "../components/macro/CentralBankCard";
import CommodityPanel from "../components/macro/CommodityPanel";
import M2Card from "../components/macro/M2Card";
import DXYCard from "../components/macro/DXYCard";
import SentimentCard from "../components/macro/SentimentCard";
import CreditHealthCard from "../components/macro/CreditHealthCard";
import InflationCard from "../components/macro/InflationCard";
import LaborCard from "../components/macro/LaborCard";
import LeadingIndicatorsCard from "../components/macro/LeadingIndicatorsCard";
import CorrelationMatrix from "../components/macro/CorrelationMatrix";
import CapitalFlowPanel from "../components/macro/CapitalFlowPanel";
import CyclePanel from "../components/macro/CyclePanel";
import QualitySpreadCard from "../components/macro/QualitySpreadCard";
import NetLiquidityCard from "../components/macro/NetLiquidityCard";
import RecessionWatchCard from "../components/macro/RecessionWatchCard";
import CommodityShortagePanel from "../components/macro/CommodityShortagePanel";
import EUSentimentPanel from "../components/macro/EUSentimentPanel";
import NordicMacroCard from "../components/macro/NordicMacroCard";
import HousingStartsCard from "../components/macro/HousingStartsCard";
import MoneyVelocityCard from "../components/macro/MoneyVelocityCard";
import OilFuturesPanel from "../components/macro/OilFuturesPanel";
import MarketTemperaturePanel from "../components/macro/MarketTemperaturePanel";
import FinancialConditionsCard from "../components/macro/FinancialConditionsCard";
import VIXTermStructureCard from "../components/macro/VIXTermStructureCard";
import CreditExcessCard from "../components/macro/CreditExcessCard";
import SectionHeader from "../components/shared/SectionHeader";
import LoadingSpinner from "../components/shared/LoadingSpinner";
import ErrorBanner from "../components/shared/ErrorBanner";
import "./Page.css";

export default function MacroPage() {
  const regime = useRegime();
  const cape = useCape();
  const buffett = useBuffett();
  const m2 = useM2();
  const fedFunds = useFedFunds();
  const dxy = useDXY();
  const centralBanks = useCentralBanks();
  const marginDebt = useMarginDebt();
  const sentiment = useSentiment();
  const creditHealth = useCreditHealth();
  const inflation = useInflation();
  const labor = useLabor();
  const commodities = useCommodities();
  const leadingIndicators = useLeadingIndicators();
  const correlations = useCorrelations();
  const capitalFlows = useCapitalFlows();
  const cycles = useCycles();
  const qualitySpread = useQualitySpread();
  const netLiquidity = useNetLiquidity();
  const recessionWatch = useRecessionWatch();
  const commodityShortage = useCommodityShortage();
  const euSentiment = useEUSentiment();
  const nordicMacro = useNordicMacro();
  const housingStarts = useHousingStarts();
  const moneyVelocity = useMoneyVelocity();
  const oilFutures = useOilFutures();
  const marketTemp = useMarketTemperature();
  const financialCond = useFinancialConditions();
  const vixTS = useVIXTermStructure();
  const creditExcess = useCreditExcess();
  const currencies = useCurrencies();

  return (
    <div className="page">
      <SectionHeader
        title="Macro Dashboard"
        subtitle="The complete macro picture. Liquidity, valuation, sentiment, and risk — everything Druckenmiller and Munger watch."
      />

      <section className="page__section">
        <h3 className="page__section-title">Macro Regime</h3>
        <p className="page__section-subtitle">
          Combines VIX, credit spreads, and yield curve into a single risk signal.
        </p>
        {regime.isLoading && <LoadingSpinner />}
        {regime.error && <ErrorBanner message="Failed to load regime data." />}
        {regime.data && <RegimePanel data={regime.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Market Temperature (Marks)</h3>
        <p className="page__section-subtitle">
          Howard Marks' "taking the temperature" composite. Combines financial conditions, VIX term structure,
          credit excess, and quality spreads into a single cycle position reading. High = excess, low = fear.
        </p>
        {marketTemp.isLoading && <LoadingSpinner />}
        {marketTemp.error && <ErrorBanner message="Failed to load market temperature." />}
        {marketTemp.data && <MarketTemperaturePanel data={marketTemp.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Recession Watch</h3>
        <p className="page__section-subtitle">
          Sahm Rule, yield curve, bank lending, delinquencies, profit margins, term premium, and inflation expectations.
          The indicators that actually predict recessions.
        </p>
        {recessionWatch.isLoading && <LoadingSpinner />}
        {recessionWatch.error && <ErrorBanner message="Failed to load recession watch data." />}
        {recessionWatch.data && <RecessionWatchCard data={recessionWatch.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Financial Conditions (NFCI)</h3>
        <p className="page__section-subtitle">
          Chicago Fed National Financial Conditions Index. Negative = loose (easy credit, risk-on).
          Positive = tight (constrained credit, risk-off). Marks: loose conditions breed the worst loans.
        </p>
        {financialCond.isLoading && <LoadingSpinner />}
        {financialCond.error && <ErrorBanner message="Failed to load financial conditions." />}
        {financialCond.data && <FinancialConditionsCard data={financialCond.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">VIX Term Structure</h3>
        <p className="page__section-subtitle">
          Contango (spot &lt; 3M) = complacency, the market expects calm. Backwardation (spot &gt; 3M) = fear,
          the market is more scared of now than the future. Marks: "Risk is highest when perception of risk is lowest."
        </p>
        {vixTS.isLoading && <LoadingSpinner />}
        {vixTS.error && <ErrorBanner message="Failed to load VIX term structure." />}
        {vixTS.data && <VIXTermStructureCard data={vixTS.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Credit Excess (CCC Spread)</h3>
        <p className="page__section-subtitle">
          When the CCC-BB spread compresses, investors are reaching for yield in the worst junk — peak credit cycle.
          When it widens, fear is real. The 5-year percentile shows how extreme the current reading is.
        </p>
        {creditExcess.isLoading && <LoadingSpinner />}
        {creditExcess.error && <ErrorBanner message="Failed to load credit excess data." />}
        {creditExcess.data && <CreditExcessCard data={creditExcess.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Cross-Asset Correlations</h3>
        <p className="page__section-subtitle">
          Rolling correlations between equities, bonds, VIX, dollar, gold, oil, and copper. When correlations break from norms, regime shifts are underway.
        </p>
        {correlations.isLoading && <LoadingSpinner />}
        {correlations.error && <ErrorBanner message="Failed to load correlation data." />}
        {correlations.data && <CorrelationMatrix data={correlations.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Capital Flows</h3>
        <p className="page__section-subtitle">
          Armstrong-inspired capital rotation model. Tracks money flowing between equities, bonds, commodities, and USD across regions.
        </p>
        {capitalFlows.isLoading && <LoadingSpinner />}
        {capitalFlows.error && <ErrorBanner message="Failed to load capital flow data." />}
        {capitalFlows.data && !capitalFlows.data.error && <CapitalFlowPanel data={capitalFlows.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Cycle Detection</h3>
        <p className="page__section-subtitle">
          FFT-based dominant cycle identification. Finds the strongest price cycles and projects current phase for each major asset.
        </p>
        {cycles.isLoading && <LoadingSpinner />}
        {cycles.error && <ErrorBanner message="Failed to load cycle data." />}
        {cycles.data && !cycles.data.error && <CyclePanel data={cycles.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Global Leading Indicators</h3>
        <p className="page__section-subtitle">
          OECD Composite Leading Indicators for US, Europe, and Nordics. CLI above 100 = expansion, below = contraction. Plus ZEW financial sentiment.
        </p>
        {euSentiment.isLoading && <LoadingSpinner />}
        {euSentiment.error && <ErrorBanner message="Failed to load EU sentiment data." />}
        {euSentiment.data && <EUSentimentPanel data={euSentiment.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Nordic Macro</h3>
        <p className="page__section-subtitle">
          Sweden: CPIF inflation, unemployment, GDP growth, Riksbank rate. Norway: industrial production. The Nordic economies you invest in.
        </p>
        {nordicMacro.isLoading && <LoadingSpinner />}
        {nordicMacro.error && <ErrorBanner message="Failed to load Nordic macro data." />}
        {nordicMacro.data && <NordicMacroCard data={nordicMacro.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Commodity Shortage Monitor</h3>
        <p className="page__section-subtitle">
          Tracks supply tightness across oil, copper, natural gas, and lumber. Rising prices + high volatility + trend acceleration = shortage risk. Baltic Dry Index for shipping demand.
        </p>
        {commodityShortage.isLoading && <LoadingSpinner />}
        {commodityShortage.error && <ErrorBanner message="Failed to load commodity shortage data." />}
        {commodityShortage.data && <CommodityShortagePanel data={commodityShortage.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Oil Futures Curve</h3>
        <p className="page__section-subtitle">
          Forward curve shape reveals market structure. Backwardation = tight supply, physical demand strong.
          Contango = ample supply, storage economics. Brent-WTI spread reflects global vs US dynamics.
        </p>
        {oilFutures.isLoading && <LoadingSpinner />}
        {oilFutures.error && <ErrorBanner message="Failed to load oil futures data." />}
        {oilFutures.data && <OilFuturesPanel data={oilFutures.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Inflation & Real Yields</h3>
        <p className="page__section-subtitle">
          CPI trend, market inflation expectations (breakevens), and real cost of capital (TIPS yield).
        </p>
        {inflation.isLoading && <LoadingSpinner />}
        {inflation.error && <ErrorBanner message="Failed to load inflation data." />}
        {inflation.data && <InflationCard data={inflation.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">M2 Money Supply</h3>
        <p className="page__section-subtitle">
          Druckenmiller's #1 indicator. "It's all about liquidity." M2 expansion = bull, contraction = bear.
        </p>
        {m2.isLoading && <LoadingSpinner />}
        {m2.error && <ErrorBanner message="Failed to load M2 data." />}
        {m2.data && <M2Card data={m2.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Net Liquidity</h3>
        <p className="page__section-subtitle">
          Druckenmiller's key metric: Fed Balance Sheet minus TGA minus Reverse Repo. This is the actual liquidity driving asset prices.
        </p>
        {netLiquidity.isLoading && <LoadingSpinner />}
        {netLiquidity.error && <ErrorBanner message="Failed to load net liquidity data." />}
        {netLiquidity.data && <NetLiquidityCard data={netLiquidity.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Money Velocity</h3>
        <p className="page__section-subtitle">
          M2 alone misleads — velocity shows if money is actually circulating. Falling velocity + rising M2 = trapped liquidity (deflationary). Rising velocity = inflationary.
        </p>
        {moneyVelocity.isLoading && <LoadingSpinner />}
        {moneyVelocity.error && <ErrorBanner message="Failed to load money velocity data." />}
        {moneyVelocity.data && <MoneyVelocityCard data={moneyVelocity.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">DXY Dollar Index</h3>
        <p className="page__section-subtitle">
          Strong dollar = tight global conditions. Weak dollar = liquidity tailwind for risk assets and EM.
        </p>
        {dxy.isLoading && <LoadingSpinner />}
        {dxy.error && <ErrorBanner message="Failed to load DXY data." />}
        {dxy.data && <DXYCard data={dxy.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Shiller CAPE Ratio</h3>
        <p className="page__section-subtitle">
          Cyclically adjusted P/E for the S&P 500. The best single long-term valuation metric.
        </p>
        {cape.isLoading && <LoadingSpinner />}
        {cape.error && <ErrorBanner message="Failed to load CAPE data." />}
        {cape.data && <CapeCard data={cape.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Buffett Indicator</h3>
        <p className="page__section-subtitle">
          Total US market cap / GDP. Warren Buffett's favourite single measure of market valuation.
        </p>
        {buffett.isLoading && <LoadingSpinner />}
        {buffett.error && <ErrorBanner message="Failed to load Buffett Indicator." />}
        {buffett.data && <BuffettCard data={buffett.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Fed Funds Rate</h3>
        <p className="page__section-subtitle">
          The most important interest rate in the world. Drives all asset prices.
        </p>
        {fedFunds.isLoading && <LoadingSpinner />}
        {fedFunds.error && <ErrorBanner message="Failed to load fed funds data." />}
        {fedFunds.data && <FedFundsCard data={fedFunds.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Central Bank Balance Sheets</h3>
        <p className="page__section-subtitle">
          Fed + ECB total assets. QE expands, QT contracts. Liquidity drives markets.
        </p>
        {centralBanks.isLoading && <LoadingSpinner />}
        {centralBanks.error && <ErrorBanner message="Failed to load central bank data." />}
        {centralBanks.data && <CentralBankCard data={centralBanks.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Margin Debt</h3>
        <p className="page__section-subtitle">
          FINRA margin debt growth rate. Rapid leverage buildup precedes crashes.
        </p>
        {marginDebt.isLoading && <LoadingSpinner />}
        {marginDebt.error && <ErrorBanner message="Failed to load margin debt data." />}
        {marginDebt.data && <MarginDebtCard data={marginDebt.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Labor Market</h3>
        <p className="page__section-subtitle">
          Unemployment rate and weekly jobless claims. Rising claims are the earliest recession warning.
        </p>
        {labor.isLoading && <LoadingSpinner />}
        {labor.error && <ErrorBanner message="Failed to load labor data." />}
        {labor.data && <LaborCard data={labor.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Housing Starts</h3>
        <p className="page__section-subtitle">
          Best US leading indicator you can get for free. Total + single-family starts. Leads employment by 12 months, GDP by 9 months. Starts/permits ratio shows builder confidence.
        </p>
        {housingStarts.isLoading && <LoadingSpinner />}
        {housingStarts.error && <ErrorBanner message="Failed to load housing starts data." />}
        {housingStarts.data && <HousingStartsCard data={housingStarts.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Leading Indicators</h3>
        <p className="page__section-subtitle">
          Building permits, manufacturing hours, durable goods, financial conditions, retail sales. These lead the economy by 3-9 months.
        </p>
        {leadingIndicators.isLoading && <LoadingSpinner />}
        {leadingIndicators.error && <ErrorBanner message="Failed to load leading indicators." />}
        {leadingIndicators.data && <LeadingIndicatorsCard data={leadingIndicators.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Economic Sentiment</h3>
        <p className="page__section-subtitle">
          Consumer confidence + industrial output. Extreme pessimism is a contrarian buy signal.
        </p>
        {sentiment.isLoading && <LoadingSpinner />}
        {sentiment.error && <ErrorBanner message="Failed to load sentiment data." />}
        {sentiment.data && <SentimentCard data={sentiment.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Credit Health</h3>
        <p className="page__section-subtitle">
          Munger: "Show me the incentives and I'll show you the outcome." Watch the debt.
        </p>
        {creditHealth.isLoading && <LoadingSpinner />}
        {creditHealth.error && <ErrorBanner message="Failed to load credit health data." />}
        {creditHealth.data && <CreditHealthCard data={creditHealth.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Quality Spread</h3>
        <p className="page__section-subtitle">
          Munger: "Invert, always invert." When BAA-AAA narrows, investors are complacent — buying junk at thin premiums. When it widens, fear is real.
        </p>
        {qualitySpread.isLoading && <LoadingSpinner />}
        {qualitySpread.error && <ErrorBanner message="Failed to load quality spread data." />}
        {qualitySpread.data && <QualitySpreadCard data={qualitySpread.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Commodities</h3>
        <p className="page__section-subtitle">
          Copper/Gold ratio signals growth vs safety. Oil affects inflation and earnings.
        </p>
        {commodities.isLoading && <LoadingSpinner />}
        {commodities.error && <ErrorBanner message="Failed to load commodity data." />}
        {commodities.data && <CommodityPanel data={commodities.data} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Currencies</h3>
        <p className="page__section-subtitle">
          Major FX pairs vs USD. Currency moves affect cross-border returns.
        </p>
        {currencies.isLoading && <LoadingSpinner />}
        {currencies.error && <ErrorBanner message="Failed to load currency data." />}
        {currencies.data && <CurrencyGrid currencies={currencies.data.currencies} />}
      </section>
    </div>
  );
}
