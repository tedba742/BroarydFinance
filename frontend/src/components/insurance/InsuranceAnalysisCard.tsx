import type { InsuranceAnalysisResult } from "../../api/insurance";

interface Props {
  result?: InsuranceAnalysisResult;
  loading: boolean;
  error?: string;
}

const FIELDS: { key: keyof NonNullable<InsuranceAnalysisResult["analysis"]>; label: string }[] = [
  { key: "thesis_summary",         label: "Thesis Summary" },
  { key: "underwriting_quality",   label: "Underwriting Quality" },
  { key: "combined_ratio_analysis",label: "Combined Ratio Analysis" },
  { key: "reserve_development",    label: "Reserve Development" },
  { key: "growth_quality",         label: "Growth Quality (Premium vs Rate)" },
  { key: "capital_compounding",    label: "Capital Compounding (BVPS / ROE)" },
  { key: "investment_portfolio",   label: "Investment Portfolio" },
  { key: "float_economics",        label: "Float Economics" },
  { key: "cycle_positioning",      label: "Cycle Positioning" },
  { key: "macro_sensitivity",      label: "Macro Sensitivity" },
  { key: "competitive_moat",       label: "Competitive Moat" },
  { key: "management_quality",     label: "Management Quality" },
  { key: "valuation",              label: "Valuation" },
];

export default function InsuranceAnalysisCard({ result, loading, error }: Props) {
  if (loading) {
    return (
      <div className="ins-analysis">
        <div style={{ color: "var(--text-secondary)", fontSize: 13 }}>
          Running insurance-specific AI analysis. This typically takes 1–3 minutes:
          web research, EDGAR fetch (if eligible), then a structured insurance schema pass.
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="ins-analysis" style={{ borderColor: "var(--red)" }}>
        <div style={{ color: "var(--red)", fontSize: 13 }}>{error}</div>
      </div>
    );
  }

  if (!result) return null;
  if (result.error) {
    return (
      <div className="ins-analysis">
        <div style={{ color: "var(--red)", fontSize: 13 }}>{result.error}</div>
      </div>
    );
  }

  const a = result.analysis;
  const c = result.company;
  const verdict = a?.verdict ?? "—";

  return (
    <div className="ins-analysis">
      <div className="ins-analysis__header">
        <div>
          <div className="ins-analysis__title">{c.name} ({c.ticker})</div>
          <div className="ins-analysis__sub">
            {c.type}{c.subtype && ` · ${c.subtype}`} · {c.country} · {c.exchange}
            {result.edgar_used ? " · EDGAR data used" : " · web-research only"}
            {result.date && ` · ${result.date}`}
          </div>
        </div>
        <span className={`ins-verdict ins-verdict--${verdict}`}>
          {verdict}
          {a?.conviction && <span style={{ opacity: 0.7, marginLeft: 6 }}>({a.conviction})</span>}
        </span>
      </div>

      {a?.parse_error && (
        <div className="ins-analysis__field-value" style={{ color: "var(--amber)" }}>
          Schema parse error — raw response below.
          <pre style={{ marginTop: 8, fontSize: 11 }}>{a.raw}</pre>
        </div>
      )}

      {a?.verdict_reasoning && (
        <div className="ins-analysis__field">
          <div className="ins-analysis__field-label">Verdict Reasoning</div>
          <div className="ins-analysis__field-value">{a.verdict_reasoning}</div>
        </div>
      )}

      {FIELDS.map(({ key, label }) => {
        const v = a?.[key];
        if (!v || typeof v !== "string") return null;
        return (
          <div key={key} className="ins-analysis__field">
            <div className="ins-analysis__field-label">{label}</div>
            <div className="ins-analysis__field-value">{v}</div>
          </div>
        );
      })}

      {a?.key_risks && a.key_risks.length > 0 && (
        <div className="ins-analysis__field">
          <div className="ins-analysis__field-label">Key Risks</div>
          <ul className="ins-analysis__risks">
            {a.key_risks.map((r, i) => <li key={i}>{r}</li>)}
          </ul>
        </div>
      )}

      {result.edgar_filings?.filings && result.edgar_filings.filings.length > 0 && (
        <div className="ins-analysis__field">
          <div className="ins-analysis__field-label">EDGAR Filings Used</div>
          <ul className="ins-analysis__risks">
            {result.edgar_filings.filings.map((f, i) => (
              <li key={i}>
                {f.form} ({f.date}){f.url ? ` — ${f.url}` : ""}
              </li>
            ))}
          </ul>
        </div>
      )}

      {result.research_sources && result.research_sources.length > 0 && (
        <div className="ins-analysis__field">
          <div className="ins-analysis__field-label">Research Sources</div>
          <div className="ins-analysis__field-value" style={{ fontSize: 11, color: "var(--text-muted)" }}>
            {result.research_sources.join(" · ")}
          </div>
        </div>
      )}
    </div>
  );
}
