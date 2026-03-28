import { useState } from "react";
import type { AnalysisData } from "../api/macro";
import { BASE } from "../api/queryClient";
import SectionHeader from "../components/shared/SectionHeader";
import LoadingSpinner from "../components/shared/LoadingSpinner";
import ErrorBanner from "../components/shared/ErrorBanner";
import "./Page.css";
import "./AnalysisPage.css";

export default function AnalysisPage() {
  const [data, setData] = useState<AnalysisData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runAnalysis = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${BASE}/api/analysis`, { method: "POST" });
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

  return (
    <div className="page">
      <SectionHeader
        title="AI Macro Analysis"
        subtitle="Local AI analysis powered by Ollama (gemma2:9b). Gathers all macro data and generates an investment outlook."
      />

      <section className="page__section">
        <div className="analysis-controls">
          <button
            className="analysis-btn"
            onClick={runAnalysis}
            disabled={loading}
          >
            {loading ? "Analyzing..." : "Generate Analysis"}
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
              Gathering macro data and running AI analysis... This may take 30-60 seconds.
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
            <summary>View raw macro data sent to AI</summary>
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
