import { useERP } from "../api/erp";
import ERPGrid from "../components/erp/ERPGrid";
import SectionHeader from "../components/shared/SectionHeader";
import LoadingSpinner from "../components/shared/LoadingSpinner";
import ErrorBanner from "../components/shared/ErrorBanner";
import "./Page.css";

export default function ERPPage() {
  const erp = useERP();

  return (
    <div className="page">
      <SectionHeader
        title="Equity Risk Premium Signals"
        subtitle="ERP = Earnings Yield (100/P/E) - 10Y Bond Yield. Green = stocks attractive vs bonds."
      />

      <section className="page__section">
        <div className="page__theory-box">
          <strong>How to read this:</strong> When the ERP is above its historical average, stocks
          offer more return per unit of risk compared to bonds — buy signal. When negative, government
          bonds yield more than stocks — rotate to bonds or hold cash. The{" "}
          <strong>TINA badge</strong> appears when bond yields drop below 2%, making stocks the
          only viable growth asset. The <strong>Rate Sensitive badge</strong> warns that a high-P/E
          stock (growth/tech) will fall disproportionately if rates rise further.
        </div>
      </section>

      {erp.isLoading && (
        <div style={{ display: "flex", justifyContent: "center", padding: 40 }}>
          <LoadingSpinner size="lg" />
        </div>
      )}
      {erp.error && <ErrorBanner message="Failed to load ERP data. Is the backend running?" />}
      {erp.data && <ERPGrid data={erp.data.erp_data} />}

      {erp.data && (
        <p className="page__note" style={{ marginTop: 24 }}>
          Historical average ERP from Damodaran (Jan 2025). P/E via ETF proxies (SPY, QQQ, EWG, EWU).
          As of {erp.data.as_of}.
        </p>
      )}
    </div>
  );
}
