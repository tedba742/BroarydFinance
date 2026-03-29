import { useState } from "react";
import { useLocation } from "react-router-dom";
import type { AnalysisData } from "../api/macro";
import { BASE } from "../api/queryClient";
import SectionHeader from "../components/shared/SectionHeader";
import LoadingSpinner from "../components/shared/LoadingSpinner";
import ErrorBanner from "../components/shared/ErrorBanner";
import "./Page.css";
import "./AnalysisPage.css";

export default function AnalysisPage() {
  const location = useLocation();
  const passedStockIds: string[] = (location.state as { stockIds?: string[] })?.stockIds ?? [];

  const [stockIds, setStockIds] = useState<string[]>(passedStockIds);
  const [data, setData] = useState<AnalysisData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runAnalysis = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${BASE}/api/analysis`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stock_ids: stockIds }),
      });
      if (!res.ok) throw new Error(`API error ${res.status}`);
      const result: AnalysisData = await res.json();
      if (result.error) {
        setError(result.error);
      }
      setData(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to generate analysis");
    } finally {
      setLoading(false);
    }
  };

  const removeStock = (id: string) => {
    setStockIds((prev) => prev.filter((s) => s !== id));
  };

  return (
    <div className="page">
      <SectionHeader
        title="AI Macro Analysis"
        subtitle="Local AI analysis powered by Ollama. Gathers all macro data and generates an investment outlook grounded in Graham, Klarman, Fisher, Malkiel, and Graham & Dodd."
      />

      <section className="page__section">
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

        <div className="analysis-controls">
          <button
            className="analysis-btn"
            onClick={runAnalysis}
            disabled={loading}
          >
            {loading
              ? "Analyzing..."
              : stockIds.length > 0
                ? `Analyze Macro + ${stockIds.length} Stock${stockIds.length > 1 ? "s" : ""}`
                : "Generate Macro Analysis"}
          </button>
          {data?.model && (
            <span className="analysis-meta">
              Model: {data.model} | {data.date}
            </span>
          )}
        </div>

        {loading && (
          <div className="analysis-loading">
            <LoadingSpinner />
            <p className="analysis-loading__text">
              {stockIds.length > 0
                ? `Researching ${stockIds.length} stock${stockIds.length > 1 ? "s" : ""} (web search + AI extraction), gathering macro data, and generating analysis... This may take 1-3 minutes.`
                : "Gathering macro data and running AI analysis... This may take 30-60 seconds."}
            </p>
          </div>
        )}

        {error && <ErrorBanner message={error} />}

        {data?.analysis && (
          <div className="analysis-result">
            <div
              className="analysis-content"
              dangerouslySetInnerHTML={{ __html: markdownToHtml(data.analysis) }}
            />
          </div>
        )}

        {data?.snapshot && (
          <details className="analysis-snapshot">
            <summary>View raw data sent to AI</summary>
            <pre className="analysis-snapshot__pre">{data.snapshot}</pre>
          </details>
        )}
      </section>
    </div>
  );
}

/** Minimal markdown → HTML (headers, bold, lists, paragraphs). */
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
    .replace(/^- (.+)$/gm, '<li>$1</li>')
    .replace(/(<li>.*<\/li>\n?)+/g, '<ul>$&</ul>')
    .replace(/\n{2,}/g, "</p><p>")
    .replace(/^/, "<p>")
    .replace(/$/, "</p>")
    .replace(/<p>(<h[234])/g, "$1")
    .replace(/(<\/h[234]>)<\/p>/g, "$1")
    .replace(/<p>(<ul>)/g, "$1")
    .replace(/(<\/ul>)<\/p>/g, "$1")
    .replace(/<p><\/p>/g, "");
}
