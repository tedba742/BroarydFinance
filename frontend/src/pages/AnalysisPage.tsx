import { useState, useEffect, useCallback } from "react";
import { useLocation } from "react-router-dom";
import type {
  MacroAnalysisData,
  StockAnalysisData,
  StockAnalysisResult,
  EdgarAnalysisData,
  SavedEdgarEntry,
  MacroAlignedData,
  QuantScores,
  PortfolioRisk,
  PriceStats,
} from "../api/macro";
import { BASE } from "../api/queryClient";
import SectionHeader from "../components/shared/SectionHeader";
import LoadingSpinner from "../components/shared/LoadingSpinner";
import ErrorBanner from "../components/shared/ErrorBanner";
import "./Page.css";
import "./AnalysisPage.css";

export default function AnalysisPage() {
  const location = useLocation();
  const passedStockIds: string[] =
    (location.state as { stockIds?: string[] })?.stockIds ?? [];

  const [stockIds, setStockIds] = useState<string[]>(passedStockIds);

  // Macro state
  const [macroData, setMacroData] = useState<MacroAnalysisData | null>(null);
  const [macroLoading, setMacroLoading] = useState(false);
  const [macroError, setMacroError] = useState<string | null>(null);

  // Stock state
  const [stockData, setStockData] = useState<StockAnalysisData | null>(null);
  const [stockLoading, setStockLoading] = useState(false);
  const [stockError, setStockError] = useState<string | null>(null);

  // EDGAR standalone state
  const [edgarCompany, setEdgarCompany] = useState("");
  const [edgarData, setEdgarData] = useState<EdgarAnalysisData | null>(null);
  const [edgarLoading, setEdgarLoading] = useState(false);
  const [edgarError, setEdgarError] = useState<string | null>(null);

  // Saved EDGAR analyses + macro cross-reference
  const [savedAnalyses, setSavedAnalyses] = useState<SavedEdgarEntry[]>([]);
  const [savingEdgar, setSavingEdgar] = useState(false);
  const [alignedData, setAlignedData] = useState<MacroAlignedData | null>(null);
  const [alignedLoading, setAlignedLoading] = useState(false);
  const [alignedError, setAlignedError] = useState<string | null>(null);

  const loadSaved = useCallback(async () => {
    try {
      const res = await fetch(`${BASE}/api/edgar/saved`);
      if (res.ok) {
        const data = await res.json();
        setSavedAnalyses(data.analyses ?? []);
      }
    } catch { /* ignore */ }
  }, []);

  useEffect(() => { loadSaved(); }, [loadSaved]);

  const saveEdgarResult = async () => {
    if (!edgarData || edgarData.error) return;
    setSavingEdgar(true);
    try {
      const res = await fetch(`${BASE}/api/edgar/save`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ company: edgarData.company }),
      });
      if (res.ok) await loadSaved();
    } catch { /* ignore */ }
    finally { setSavingEdgar(false); }
  };

  const deleteSaved = async (company: string) => {
    await fetch(`${BASE}/api/edgar/saved/${encodeURIComponent(company)}`, { method: "DELETE" });
    await loadSaved();
  };

  const runMacroAligned = async () => {
    setAlignedLoading(true);
    setAlignedError(null);
    try {
      const res = await fetch(`${BASE}/api/analysis/macro-aligned`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      if (!res.ok) throw new Error(`API error ${res.status}`);
      const result: MacroAlignedData = await res.json();
      if (result.error) setAlignedError(result.error);
      setAlignedData(result);
    } catch (e) {
      setAlignedError(e instanceof Error ? e.message : "Cross-reference failed");
    } finally {
      setAlignedLoading(false);
    }
  };

  const runMacro = async () => {
    setMacroLoading(true);
    setMacroError(null);
    try {
      const res = await fetch(`${BASE}/api/analysis/macro`, { method: "POST" });
      if (!res.ok) throw new Error(`API error ${res.status}`);
      const result: MacroAnalysisData = await res.json();
      if (result.error) setMacroError(result.error);
      setMacroData(result);
    } catch (e) {
      setMacroError(
        e instanceof Error ? e.message : "Failed to generate macro analysis"
      );
    } finally {
      setMacroLoading(false);
    }
  };

  const runStocks = async () => {
    if (stockIds.length === 0) return;
    setStockLoading(true);
    setStockError(null);
    try {
      const res = await fetch(`${BASE}/api/analysis/stocks`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stock_ids: stockIds }),
      });
      if (!res.ok) throw new Error(`API error ${res.status}`);
      const result: StockAnalysisData = await res.json();
      if (result.error) setStockError(result.error);
      setStockData(result);
    } catch (e) {
      setStockError(
        e instanceof Error ? e.message : "Failed to generate stock analysis"
      );
    } finally {
      setStockLoading(false);
    }
  };

  const runBoth = async () => {
    // Fire both in parallel
    const macroP = runMacro();
    const stockP = stockIds.length > 0 ? runStocks() : Promise.resolve();
    await Promise.all([macroP, stockP]);
  };

  const runEdgar = async () => {
    if (!edgarCompany.trim()) return;
    setEdgarLoading(true);
    setEdgarError(null);
    try {
      const res = await fetch(`${BASE}/api/edgar/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ company: edgarCompany.trim() }),
      });
      if (!res.ok) throw new Error(`API error ${res.status}`);
      const result: EdgarAnalysisData = await res.json();
      if (result.error) setEdgarError(result.error);
      setEdgarData(result);
    } catch (e) {
      setEdgarError(
        e instanceof Error ? e.message : "Failed to fetch EDGAR filings"
      );
    } finally {
      setEdgarLoading(false);
    }
  };

  const removeStock = (id: string) => {
    setStockIds((prev) => prev.filter((s) => s !== id));
  };

  return (
    <div className="page">
      <SectionHeader
        title="AI Investment Analysis"
        subtitle="Split-call architecture: macro and stock analyses run independently via Ollama. Structured output with cross-source signal comparison."
      />

      <section className="page__section">
        {/* Stock selection tags */}
        {stockIds.length > 0 && (
          <div className="analysis-stocks">
            <span className="analysis-stocks__label">Selected stocks:</span>
            <div className="analysis-stocks__tags">
              {stockIds.map((id) => (
                <span key={id} className="analysis-stocks__tag">
                  {id}
                  <button
                    className="analysis-stocks__tag-remove"
                    onClick={() => removeStock(id)}
                  >
                    x
                  </button>
                </span>
              ))}
            </div>
            <button
              className="analysis-stocks__clear"
              onClick={() => setStockIds([])}
            >
              Clear all
            </button>
          </div>
        )}

        {/* Action buttons */}
        <div className="analysis-controls">
          <button
            className="analysis-btn"
            onClick={runMacro}
            disabled={macroLoading || stockLoading}
          >
            {macroLoading ? "Analyzing..." : "Run Macro Analysis"}
          </button>

          {stockIds.length > 0 && (
            <button
              className="analysis-btn analysis-btn--stock"
              onClick={runStocks}
              disabled={macroLoading || stockLoading}
            >
              {stockLoading
                ? "Researching..."
                : `Analyze ${stockIds.length} Stock${stockIds.length > 1 ? "s" : ""}`}
            </button>
          )}

          {stockIds.length > 0 && (
            <button
              className="analysis-btn analysis-btn--both"
              onClick={runBoth}
              disabled={macroLoading || stockLoading}
            >
              Run Both
            </button>
          )}

          {(macroData?.model || stockData?.model) && (
            <span className="analysis-meta">
              Model: {macroData?.model || stockData?.model} |{" "}
              {macroData?.date || stockData?.date}
            </span>
          )}
        </div>

        {/* Loading states */}
        {macroLoading && (
          <div className="analysis-loading">
            <LoadingSpinner />
            <p className="analysis-loading__text">
              Gathering macro data and running AI analysis... ~30-60 seconds.
            </p>
          </div>
        )}

        {stockLoading && (
          <div className="analysis-loading">
            <LoadingSpinner />
            <p className="analysis-loading__text">
              Deep-researching {stockIds.length} stock
              {stockIds.length > 1 ? "s" : ""} across 8 dimensions (financials,
              earnings calls, news, insiders, competition, alternative data,
              social sentiment, risks), analyzing SEC EDGAR filings (4 quarterly + 1 annual),
              compressing research, and generating structured analysis...
              This may take 4-8 minutes per stock.
            </p>
          </div>
        )}

        {/* Errors */}
        {macroError && <ErrorBanner message={macroError} />}
        {stockError && <ErrorBanner message={stockError} />}

        {/* Macro results */}
        {macroData?.analysis && (
          <div className="analysis-result">
            <h2 className="analysis-result__title">Macro Analysis</h2>
            <div
              className="analysis-content"
              dangerouslySetInnerHTML={{
                __html: markdownToHtml(macroData.analysis),
              }}
            />
          </div>
        )}

        {/* Portfolio risk panel */}
        {stockData?.portfolio_risk && (
          <PortfolioRiskPanel risk={stockData.portfolio_risk} />
        )}

        {/* Stock results — structured cards */}
        {stockData?.stocks && stockData.stocks.length > 0 && (
          <div className="analysis-stock-results">
            <h2 className="analysis-result__title">Stock Analyses</h2>
            {stockData.stocks.map((stock, i) => (
              <StockCard key={stock.company_name || i} stock={stock} />
            ))}
          </div>
        )}

        {/* Raw snapshot */}
        {macroData?.snapshot && (
          <details className="analysis-snapshot">
            <summary>View raw macro data sent to AI</summary>
            <pre className="analysis-snapshot__pre">{macroData.snapshot}</pre>
          </details>
        )}
      </section>

      {/* ---- EDGAR Deep-Dive Section ---- */}
      <section className="page__section">
        <h3 className="page__section-title">SEC EDGAR Filing Analysis</h3>
        <p className="page__section-subtitle">
          Deep-dive into any US-listed company's official SEC filings. Fetches the last 4 quarterly
          reports (10-Q) and most recent annual report (10-K), extracts structured data with AI, and
          synthesizes quarterly trends. Save analyses to cross-reference with macro conditions.
        </p>

        <div className="edgar-controls">
          <input
            className="edgar-input"
            type="text"
            placeholder="Company name (e.g. Apple Inc, Microsoft Corp)"
            value={edgarCompany}
            onChange={(e) => setEdgarCompany(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && runEdgar()}
            disabled={edgarLoading}
          />
          <button
            className="analysis-btn analysis-btn--edgar"
            onClick={runEdgar}
            disabled={edgarLoading || !edgarCompany.trim()}
          >
            {edgarLoading ? "Fetching & Analyzing..." : "Analyze SEC Filings"}
          </button>
        </div>

        {edgarLoading && (
          <div className="analysis-loading">
            <LoadingSpinner />
            <p className="analysis-loading__text">
              Fetching SEC filings (4 quarterly + 1 annual), extracting key sections,
              AI-summarizing each filing, and synthesizing quarterly trends...
              This takes 2-5 minutes.
            </p>
          </div>
        )}

        {edgarError && <ErrorBanner message={edgarError} />}

        {edgarData && !edgarData.error && (
          <>
            <div className="edgar-save-bar">
              <button
                className="analysis-btn analysis-btn--save"
                onClick={saveEdgarResult}
                disabled={savingEdgar}
              >
                {savingEdgar ? "Saving..." : "Save for Macro Cross-Reference"}
              </button>
            </div>
            <EdgarResultPanel data={edgarData} />
          </>
        )}
      </section>

      {/* ---- Saved Analyses + Macro Cross-Reference ---- */}
      <section className="page__section">
        <h3 className="page__section-title">Macro + SEC Filing Cross-Reference</h3>
        <p className="page__section-subtitle">
          Save multiple company SEC analyses, then cross-reference them with the current macro
          environment. Find which companies are riding macro tailwinds vs fighting headwinds.
        </p>

        {savedAnalyses.length > 0 ? (
          <div className="saved-analyses">
            <div className="saved-analyses__list">
              {savedAnalyses.map((s) => (
                <div key={s.company} className="saved-analyses__item">
                  <div className="saved-analyses__info">
                    <span className="saved-analyses__name">{s.company}</span>
                    <span className="saved-analyses__meta">
                      {s.num_filings} filings | saved {s.saved_at}
                    </span>
                  </div>
                  <button
                    className="saved-analyses__delete"
                    onClick={() => deleteSaved(s.company)}
                    title="Remove"
                  >
                    x
                  </button>
                </div>
              ))}
            </div>
            <button
              className="analysis-btn analysis-btn--aligned"
              onClick={runMacroAligned}
              disabled={alignedLoading}
            >
              {alignedLoading
                ? "Cross-Referencing..."
                : `Cross-Reference ${savedAnalyses.length} Companies with Macro`}
            </button>
          </div>
        ) : (
          <p className="saved-analyses__empty">
            No saved analyses yet. Run an EDGAR analysis above and click "Save for Macro Cross-Reference".
          </p>
        )}

        {alignedLoading && (
          <div className="analysis-loading">
            <LoadingSpinner />
            <p className="analysis-loading__text">
              Loading saved SEC analyses, gathering current macro data, and running
              AI cross-reference analysis... 2-4 minutes.
            </p>
          </div>
        )}

        {alignedError && <ErrorBanner message={alignedError} />}

        {alignedData?.analysis && (
          <div className="analysis-result aligned-result">
            <div className="aligned-result__header">
              <h2 className="analysis-result__title">Macro-Aligned Analysis</h2>
              <span className="analysis-meta">
                {alignedData.companies_used.length} companies | {alignedData.model} | {alignedData.date}
              </span>
            </div>
            <div className="aligned-result__companies">
              {alignedData.companies_used.map((c) => (
                <span key={c} className="aligned-result__company-tag">{c}</span>
              ))}
            </div>
            <div
              className="analysis-content"
              dangerouslySetInnerHTML={{ __html: markdownToHtml(alignedData.analysis) }}
            />
          </div>
        )}
      </section>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Structured stock card                                               */
/* ------------------------------------------------------------------ */

function StockCard({ stock }: { stock: StockAnalysisResult }) {
  // If JSON parse failed, show raw
  if (stock.parse_error && stock.raw_analysis) {
    return (
      <div className="stock-card">
        <div className="stock-card__header">
          <h3>{stock.company_name}</h3>
        </div>
        <div
          className="analysis-content"
          dangerouslySetInnerHTML={{
            __html: markdownToHtml(stock.raw_analysis),
          }}
        />
      </div>
    );
  }

  const verdictClass =
    stock.verdict === "BUY"
      ? "stock-card__verdict--buy"
      : stock.verdict === "AVOID"
        ? "stock-card__verdict--avoid"
        : "stock-card__verdict--hold";

  return (
    <div className="stock-card">
      <div className="stock-card__header">
        <h3>{stock.company_name}</h3>
        {stock.verdict && (
          <span className={`stock-card__verdict ${verdictClass}`}>
            {stock.verdict}
            {stock.conviction && (
              <span className="stock-card__conviction">
                {" "}
                ({stock.conviction})
              </span>
            )}
          </span>
        )}
      </div>

      {stock.verdict_reasoning && (
        <p className="stock-card__reasoning">{stock.verdict_reasoning}</p>
      )}

      {/* Quant factor scores */}
      {stock.quant_scores && <QuantScoreBar scores={stock.quant_scores} />}

      {/* Price & risk stats */}
      {stock.price_stats && <PriceStatsBar stats={stock.price_stats} />}

      <div className="stock-card__grid">
        <CardField label="Revenue Growth" value={stock.revenue_growth} />
        <CardField label="Margin Trends" value={stock.margin_trends} />
        <CardField label="Valuation" value={stock.valuation_summary} />
        <CardField label="Economic Profit (Mauboussin)" value={stock.economic_profit} />
        <CardField label="Competitive Moat" value={stock.competitive_moat} />
        <CardField label="Management Tone" value={stock.management_tone} />
        <CardField label="Insider Activity" value={stock.insider_activity} />
        <CardField label="Analyst Consensus" value={stock.analyst_consensus} />
        <CardField
          label="Alternative Data"
          value={stock.alternative_data_insights}
        />
        <CardField
          label="Upcoming Catalysts"
          value={stock.catalyst_timeline}
        />
      </div>

      {/* Bull vs Bear */}
      <div className="stock-card__cases">
        <div className="stock-card__case stock-card__case--bull">
          <h4>Bull Case</h4>
          <p>{stock.bull_case || "—"}</p>
        </div>
        <div className="stock-card__case stock-card__case--bear">
          <h4>Bear Case</h4>
          <p>{stock.bear_case || "—"}</p>
        </div>
      </div>

      {/* Risks */}
      {stock.key_risks && stock.key_risks.length > 0 && (
        <div className="stock-card__risks">
          <h4>Key Risks</h4>
          <ul>
            {stock.key_risks.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Contradictions */}
      {stock.cross_source_contradictions &&
        stock.cross_source_contradictions !== "Data unavailable" && (
          <div className="stock-card__contradictions">
            <h4>Signal Contradictions</h4>
            <p>{stock.cross_source_contradictions}</p>
          </div>
        )}

      {/* EDGAR filings */}
      <EdgarFilingsSection stock={stock} />

      {/* Sources */}
      {stock.sources && stock.sources.length > 0 && (
        <details className="stock-card__sources">
          <summary>
            {stock.sources.length} source{stock.sources.length > 1 ? "s" : ""}
          </summary>
          <ul>
            {stock.sources.map((s, i) => (
              <li key={i} className="stock-card__source-url">
                {s}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

function CardField({
  label,
  value,
}: {
  label: string;
  value?: string;
}) {
  if (!value || value === "Data unavailable") return null;
  return (
    <div className="stock-card__field">
      <span className="stock-card__field-label">{label}</span>
      <p className="stock-card__field-value">{value}</p>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Quant factor score bar                                              */
/* ------------------------------------------------------------------ */

function QuantScoreBar({ scores }: { scores: QuantScores }) {
  const factors: { key: keyof QuantScores; label: string; invert?: boolean }[] = [
    { key: "composite_score", label: "Composite" },
    { key: "value_score", label: "Value" },
    { key: "quality_score", label: "Quality" },
    { key: "momentum_score", label: "Momentum" },
    { key: "growth_score", label: "Growth" },
    { key: "risk_score", label: "Risk", invert: true },
  ];

  return (
    <div className="quant-bar">
      <span className="quant-bar__label">
        Factor Scores (vs {scores.universe_size} stocks)
      </span>
      <div className="quant-bar__factors">
        {factors.map(({ key, label, invert }) => {
          const val = scores[key] as number;
          const color = invert
            ? val >= 70 ? "var(--red, #dc2626)" : val <= 30 ? "#059669" : "#d97706"
            : val >= 70 ? "#059669" : val <= 30 ? "var(--red, #dc2626)" : "#d97706";
          return (
            <div key={key} className="quant-bar__factor">
              <span className="quant-bar__factor-name">{label}</span>
              <div className="quant-bar__track">
                <div
                  className="quant-bar__fill"
                  style={{ width: `${val}%`, background: color }}
                />
              </div>
              <span className="quant-bar__val" style={{ color }}>{val}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Portfolio risk panel                                                */
/* ------------------------------------------------------------------ */

function PortfolioRiskPanel({ risk }: { risk: PortfolioRisk }) {
  const exp = risk.factor_exposures;
  return (
    <div className="portfolio-risk">
      <h2 className="analysis-result__title">
        Portfolio Risk Model ({risk.num_stocks} stocks)
      </h2>
      <div className="portfolio-risk__grid">
        <div className="portfolio-risk__exposures">
          <h4>Factor Exposures</h4>
          <div className="portfolio-risk__bars">
            {(["value", "quality", "momentum", "growth", "risk"] as const).map((f) => (
              <div key={f} className="portfolio-risk__bar-row">
                <span className="portfolio-risk__bar-label">{f}</span>
                <div className="quant-bar__track">
                  <div
                    className="quant-bar__fill"
                    style={{
                      width: `${exp[f]}%`,
                      background: f === "risk"
                        ? exp[f] >= 70 ? "#dc2626" : exp[f] <= 30 ? "#059669" : "#d97706"
                        : exp[f] >= 70 ? "#059669" : exp[f] <= 30 ? "#dc2626" : "#d97706",
                    }}
                  />
                </div>
                <span className="portfolio-risk__bar-val">{exp[f]}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="portfolio-risk__stats">
          <h4>Portfolio Signals</h4>
          <div className="portfolio-risk__stat">
            <span>Avg Composite</span>
            <strong>{risk.avg_composite}/100</strong>
          </div>
          <div className="portfolio-risk__stat">
            <span>Diversification</span>
            <strong>{risk.factor_diversification}</strong>
          </div>
          <div className="portfolio-risk__tilts">
            {risk.factor_tilts.map((t, i) => (
              <span key={i} className="portfolio-risk__tilt-tag">{t}</span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Price & risk stats bar                                              */
/* ------------------------------------------------------------------ */

function PriceStatsBar({ stats }: { stats: PriceStats }) {
  const fromHigh = stats.pct_from_52w_high;
  const ddColor =
    stats.max_drawdown_pct >= 30 ? "#dc2626" : stats.max_drawdown_pct >= 15 ? "#d97706" : "#059669";
  const fromHighColor =
    fromHigh <= -30 ? "#dc2626" : fromHigh <= -15 ? "#d97706" : "#059669";

  return (
    <div className="price-stats">
      <span className="price-stats__label">
        Price & Risk ({stats.period || "1Y"})
      </span>
      <div className="price-stats__grid">
        <div className="price-stats__item">
          <span className="price-stats__key">Price</span>
          <span className="price-stats__val">${stats.current_price}</span>
        </div>
        <div className="price-stats__item">
          <span className="price-stats__key">Return</span>
          <span
            className="price-stats__val"
            style={{ color: stats.total_return_pct >= 0 ? "#059669" : "#dc2626" }}
          >
            {stats.total_return_pct > 0 ? "+" : ""}
            {stats.total_return_pct}%
          </span>
        </div>
        <div className="price-stats__item">
          <span className="price-stats__key">Volatility</span>
          <span className="price-stats__val">
            {stats.annualized_volatility != null ? `${stats.annualized_volatility}%` : "—"}
          </span>
        </div>
        <div className="price-stats__item">
          <span className="price-stats__key">Max Drawdown</span>
          <span className="price-stats__val" style={{ color: ddColor }}>
            -{stats.max_drawdown_pct}%
          </span>
        </div>
        <div className="price-stats__item">
          <span className="price-stats__key">52W Range</span>
          <span className="price-stats__val">
            ${stats.low_52w} — ${stats.high_52w}
          </span>
        </div>
        <div className="price-stats__item">
          <span className="price-stats__key">From 52W High</span>
          <span className="price-stats__val" style={{ color: fromHighColor }}>
            {fromHigh}%
          </span>
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* EDGAR result panel (standalone)                                     */
/* ------------------------------------------------------------------ */

function EdgarResultPanel({ data }: { data: EdgarAnalysisData }) {
  const { filings, trend_analysis, filing_count } = data;
  const totalFilings = (filing_count?.["10-K"] ?? 0) + (filing_count?.["10-Q"] ?? 0);

  return (
    <div className="edgar-panel">
      <div className="edgar-panel__header">
        <h3>{data.company}</h3>
        <span className="edgar-panel__meta">
          CIK: {data.cik ?? "?"} | {totalFilings} filings analyzed
          ({filing_count?.["10-K"] ?? 0} annual, {filing_count?.["10-Q"] ?? 0} quarterly)
        </span>
      </div>

      {trend_analysis && (
        <div className="edgar-panel__trend">
          <h4>Quarterly Trend Analysis</h4>
          <div
            className="analysis-content"
            dangerouslySetInnerHTML={{ __html: markdownToHtml(trend_analysis) }}
          />
        </div>
      )}

      {filings.length > 0 && (
        <div className="edgar-panel__filings">
          <h4>Individual Filing Summaries</h4>
          {filings.map((f, i) => (
            <details key={i} className="edgar-filing">
              <summary className="edgar-filing__header">
                <span className={`edgar-filing__badge edgar-filing__badge--${f.form === "10-K" ? "annual" : "quarterly"}`}>
                  {f.form}
                </span>
                <span className="edgar-filing__date">Filed {f.date}</span>
                {f.text_length > 0 && (
                  <span className="edgar-filing__size">
                    {Math.round(f.text_length / 1000)}K chars extracted
                  </span>
                )}
              </summary>
              {f.summary ? (
                <div
                  className="edgar-filing__summary analysis-content"
                  dangerouslySetInnerHTML={{ __html: markdownToHtml(f.summary) }}
                />
              ) : (
                <p className="edgar-filing__empty">No summary available for this filing.</p>
              )}
              {f.url && (
                <a
                  className="edgar-filing__link"
                  href={f.url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  View original filing on SEC.gov
                </a>
              )}
            </details>
          ))}
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* EDGAR filings section in stock card                                 */
/* ------------------------------------------------------------------ */

function EdgarFilingsSection({ stock }: { stock: StockAnalysisResult }) {
  const edgar = stock.edgar_filings;
  if (!edgar || !edgar.filings?.length) return null;

  return (
    <div className="stock-card__edgar">
      <h4>
        SEC Filings ({edgar.filing_count?.["10-K"] ?? 0} annual,{" "}
        {edgar.filing_count?.["10-Q"] ?? 0} quarterly)
      </h4>
      {edgar.trend_analysis && (
        <details className="stock-card__edgar-trend">
          <summary>Quarterly Trend Analysis</summary>
          <div
            className="analysis-content"
            dangerouslySetInnerHTML={{ __html: markdownToHtml(edgar.trend_analysis) }}
          />
        </details>
      )}
      <div className="stock-card__edgar-links">
        {edgar.filings.map((f, i) => (
          <a
            key={i}
            className="stock-card__edgar-link"
            href={f.url}
            target="_blank"
            rel="noopener noreferrer"
          >
            {f.form} ({f.date})
          </a>
        ))}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Minimal markdown → HTML                                             */
/* ------------------------------------------------------------------ */

function markdownToHtml(md: string): string {
  return md
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/^### (.+)$/gm, '<h4 class="analysis-h4">$1</h4>')
    .replace(/^## (.+)$/gm, '<h3 class="analysis-h3">$1</h3>')
    .replace(/^# (.+)$/gm, '<h2 class="analysis-h2">$1</h2>')
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/^- (.+)$/gm, "<li>$1</li>")
    .replace(/(<li>.*<\/li>\n?)+/g, "<ul>$&</ul>")
    .replace(/\n{2,}/g, "</p><p>")
    .replace(/^/, "<p>")
    .replace(/$/, "</p>")
    .replace(/<p>(<h[234])/g, "$1")
    .replace(/(<\/h[234]>)<\/p>/g, "$1")
    .replace(/<p>(<ul>)/g, "$1")
    .replace(/(<\/ul>)<\/p>/g, "$1")
    .replace(/<p><\/p>/g, "");
}
