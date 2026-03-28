import { useIndices } from "../api/indices";
import { useBonds } from "../api/bonds";
import IndexGrid from "../components/indices/IndexGrid";
import BondYieldTable from "../components/bonds/BondYieldTable";
import SectionHeader from "../components/shared/SectionHeader";
import LoadingSpinner from "../components/shared/LoadingSpinner";
import ErrorBanner from "../components/shared/ErrorBanner";
import "./Page.css";

export default function DashboardPage() {
  const indices = useIndices();
  const bonds = useBonds();

  return (
    <div className="page">
      <SectionHeader
        title="Market Overview"
        subtitle="Major indices and government bond yields at a glance"
      />

      <section className="page__section">
        <h3 className="page__section-title">Equity Indices</h3>
        {indices.isLoading && <LoadingSpinner />}
        {indices.error && <ErrorBanner message="Failed to load index data. Is the backend running?" />}
        {indices.data && <IndexGrid indices={indices.data.indices} />}
      </section>

      <section className="page__section">
        <h3 className="page__section-title">Government Bond Yields (10Y)</h3>
        <p className="page__section-subtitle">
          Rising yields compress equity valuations. Watch for inversion as a recession signal.
        </p>
        {bonds.isLoading && <LoadingSpinner />}
        {bonds.error && <ErrorBanner message="Failed to load bond data." />}
        {bonds.data && <BondYieldTable bonds={bonds.data.bonds} compact />}
      </section>
    </div>
  );
}
