import { useState } from "react";
import {
  useAnalyzeInsuranceCompany,
  useInsuranceChecklist,
  useInsuranceMacro,
  useInsuranceSector,
  useInsuranceUniverse,
  useRefreshAll,
  useRefreshCompany,
} from "../api/insurance";
import InsuranceSectorDashboardPanel from "../components/insurance/InsuranceSectorDashboard";
import InsuranceLeaderboard from "../components/insurance/InsuranceLeaderboard";
import InsuranceChecklistPanel from "../components/insurance/InsuranceChecklist";
import InsuranceAnalysisCard from "../components/insurance/InsuranceAnalysisCard";
import SectionHeader from "../components/shared/SectionHeader";
import LoadingSpinner from "../components/shared/LoadingSpinner";
import ErrorBanner from "../components/shared/ErrorBanner";
import "../components/insurance/InsurancePage.css";
import "./Page.css";

export default function InsurancePage() {
  const universe = useInsuranceUniverse();
  const sector = useInsuranceSector();
  const macro = useInsuranceMacro();
  const checklist = useInsuranceChecklist();
  const analyze = useAnalyzeInsuranceCompany();
  const refreshOne = useRefreshCompany();
  const refreshAll = useRefreshAll();

  const [selected, setSelected] = useState<string | undefined>();
  const [refreshing, setRefreshing] = useState<Set<string>>(new Set());
  const [refreshSummary, setRefreshSummary] = useState<string | null>(null);
  const [refreshErr, setRefreshErr] = useState<string | null>(null);

  const handleSelect = (ticker: string) => {
    setSelected(ticker);
  };

  const handleAnalyze = () => {
    if (!selected) return;
    analyze.mutate(selected);
  };

  const handleRefreshOne = (ticker: string) => {
    setRefreshErr(null);
    setRefreshing((prev) => new Set(prev).add(ticker));
    refreshOne.mutate(ticker, {
      onSuccess: (r) => {
        if (!r.ok) setRefreshErr(`${ticker}: ${r.error ?? "refresh failed"}`);
        else setRefreshSummary(`Refreshed ${r.company ?? ticker} (confidence ${r.confidence ?? "?"}).`);
      },
      onError: (e) => setRefreshErr(`${ticker}: ${String(e)}`),
      onSettled: () => {
        setRefreshing((prev) => {
          const next = new Set(prev);
          next.delete(ticker);
          return next;
        });
      },
    });
  };

  const handleRefreshAll = () => {
    setRefreshErr(null);
    setRefreshSummary("Refreshing all 13 companies in parallel — this may take 1–3 minutes…");
    const allTickers = new Set(universe.data?.companies.map((c) => c.ticker) ?? []);
    setRefreshing(allTickers);
    refreshAll.mutate(undefined, {
      onSuccess: (r) => {
        setRefreshSummary(`Refresh complete — ${r.n_ok} updated, ${r.n_failed} failed.`);
      },
      onError: (e) => setRefreshErr(`Refresh-all failed: ${String(e)}`),
      onSettled: () => setRefreshing(new Set()),
    });
  };

  const universeLoading = universe.isLoading || sector.isLoading || checklist.isLoading;
  const universeError = universe.error || sector.error || checklist.error;

  return (
    <div className="page">
      <SectionHeader
        title="Insurance"
        subtitle="Curated universe of best-in-class P&C / specialty insurance compounders. Combined ratio is the primary lens — book value compounds when CR is sustainably below 95%."
      />

      {universeLoading && <LoadingSpinner />}
      {universeError && <ErrorBanner message={String(universeError)} />}

      {sector.data && (
        <div className="page__section">
          <InsuranceSectorDashboardPanel sector={sector.data} macro={macro.data} />
        </div>
      )}

      <div className="ins-grid">
        <div>
          {sector.data && universe.data && (
            <div className="page__section">
              <div className="page__section-title ins-section-title-row">
                <span>
                  Universe leaderboard
                  <span className="ins-section-hint">
                    Click a row to select. Use ↻ to refresh that company's CR/ROE.
                  </span>
                </span>
                <button
                  className="ins-button ins-button--ghost ins-button--plain"
                  onClick={handleRefreshAll}
                  disabled={refreshAll.isPending || refreshOne.isPending}
                >
                  {refreshAll.isPending ? "Refreshing all…" : "↻ Refresh all"}
                </button>
              </div>
              <InsuranceLeaderboard
                leaderboard={sector.data.leaderboard}
                universe={universe.data.companies}
                selected={selected}
                refreshing={refreshing}
                onSelect={handleSelect}
                onRefresh={handleRefreshOne}
              />
              {refreshSummary && (
                <div className="ins-refresh-summary ins-refresh-summary--ok">{refreshSummary}</div>
              )}
              {refreshErr && (
                <div className="ins-refresh-summary ins-refresh-summary--err">{refreshErr}</div>
              )}
              <div className="ins-action-row">
                <button
                  className="ins-button"
                  onClick={handleAnalyze}
                  disabled={!selected || analyze.isPending}
                >
                  {analyze.isPending
                    ? "Analyzing…"
                    : selected
                    ? `Run AI analysis on ${selected}`
                    : "Select a company first"}
                </button>
                {analyze.data && analyze.data.company?.ticker !== selected && (
                  <span className="ins-action-row__hint">
                    (Last result: {analyze.data.company?.name})
                  </span>
                )}
              </div>
            </div>
          )}

          <InsuranceAnalysisCard
            result={analyze.data}
            loading={analyze.isPending}
            error={analyze.error ? String(analyze.error) : undefined}
          />
        </div>

        <InsuranceChecklistPanel checklist={checklist.data} />
      </div>
    </div>
  );
}
