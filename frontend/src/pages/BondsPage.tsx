import { useBonds } from "../api/bonds";
import BondYieldTable from "../components/bonds/BondYieldTable";
import YieldCurveChart from "../components/bonds/YieldCurveChart";
import SectionHeader from "../components/shared/SectionHeader";
import LoadingSpinner from "../components/shared/LoadingSpinner";
import ErrorBanner from "../components/shared/ErrorBanner";
import "./Page.css";

export default function BondsPage() {
  const bonds = useBonds();

  return (
    <div className="page">
      <SectionHeader
        title="Government Bond Yields"
        subtitle="Track yields across countries. Rising yields increase the risk-free rate, compressing stock valuations."
      />

      <section className="page__section">
        <h3 className="page__section-title">Yield Curve — US / DE / FR</h3>
        <p className="page__section-subtitle">
          An inverted curve (short rates {'>'} long rates) has historically predicted recessions.
          Negative 2Y/10Y spread shown in red.
        </p>
        <YieldCurveChart />
      </section>

      <section className="page__section">
        <h3 className="page__section-title">All Bond Yields</h3>
        {bonds.isLoading && <LoadingSpinner />}
        {bonds.error && <ErrorBanner message="Failed to load bond data. Is the backend running?" />}
        {bonds.data && <BondYieldTable bonds={bonds.data.bonds} />}
        {bonds.data && (
          <p className="page__note">
            Data source: Riksbank SWEA API (US, DE, FR, UK, JP, SE). Yield curve via ECB (Euro area) and Riksbank (SE). Updated daily.
          </p>
        )}
      </section>
    </div>
  );
}
