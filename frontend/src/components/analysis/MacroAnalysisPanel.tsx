import { useState } from "react";
import "./MacroAnalysisPanel.css";

interface Props {
  analysis: string;
  model?: string;
  date?: string;
  snapshot?: string;
}

interface Section {
  number: number;
  title: string;
  body: string;
}

// Section metadata for visual treatment
const SECTION_META: Record<string, { color: string; icon: string; priority?: boolean }> = {
  "MACRO REGIME": { color: "#3b82f6", icon: "pulse" },
  "CAPITAL FLOW": { color: "#8b5cf6", icon: "flow" },
  "CROSS-ASSET": { color: "#6366f1", icon: "link" },
  "CYCLE": { color: "#0ea5e9", icon: "cycle" },
  "BOND": { color: "#14b8a6", icon: "bond" },
  "EQUITY RISK": { color: "#f59e0b", icon: "scale" },
  "VALUATION": { color: "#ef4444", icon: "chart" },
  "LEADING": { color: "#10b981", icon: "ahead" },
  "LIQUIDITY": { color: "#06b6d4", icon: "drop" },
  "CONTRADICTION": { color: "#f97316", icon: "warn" },
  "POSITIONING": { color: "#22c55e", icon: "target", priority: true },
  "RISK ASSESSMENT": { color: "#dc2626", icon: "shield", priority: true },
  "RECESSION": { color: "#dc2626", icon: "alert" },
};

function getSectionMeta(title: string): { color: string; icon: string; priority?: boolean } {
  const upper = title.toUpperCase();
  for (const [key, meta] of Object.entries(SECTION_META)) {
    if (upper.includes(key)) return meta;
  }
  return { color: "#64748b", icon: "doc" };
}

const ICON_MAP: Record<string, string> = {
  pulse: "\u25C9",   // ◉
  flow: "\u21C6",    // ⇆
  link: "\u2194",    // ↔
  cycle: "\u21BB",   // ↻
  bond: "\u25A0",    // ■
  scale: "\u2696",   // ⚖
  chart: "\u25B2",   // ▲
  ahead: "\u279C",   // ➜
  drop: "\u25CF",    // ●
  warn: "\u26A0",    // ⚠
  target: "\u25CE",  // ◎
  shield: "\u25C6",  // ◆
  alert: "\u25B6",   // ▶
  doc: "\u25CB",     // ○
};

function parseSections(md: string): Section[] {
  const sections: Section[] = [];
  // Match ### N. TITLE or ## N. TITLE
  const regex = /^#{2,3}\s*(\d+)\.\s*(.+)$/gm;
  let lastIndex = 0;
  let lastSection: Section | null = null;
  let match;

  while ((match = regex.exec(md)) !== null) {
    if (lastSection) {
      lastSection.body = md.slice(lastIndex, match.index).trim();
      sections.push(lastSection);
    }
    lastSection = {
      number: parseInt(match[1]),
      title: match[2].trim(),
      body: "",
    };
    lastIndex = match.index + match[0].length;
  }

  if (lastSection) {
    lastSection.body = md.slice(lastIndex).trim();
    sections.push(lastSection);
  }

  // If no sections found, treat entire text as one section
  if (sections.length === 0 && md.trim()) {
    sections.push({ number: 1, title: "Analysis", body: md.trim() });
  }

  return sections;
}

// Highlight numbers, percentages, and signal words in text
function highlightText(html: string): string {
  // Highlight percentages and numbers with context
  html = html.replace(
    /(\d+\.?\d*)\s*(%|pp|bps?|bp)/g,
    '<span class="macro-hl macro-hl--num">$1$2</span>'
  );
  // Highlight dollar amounts
  html = html.replace(
    /\$(\d+\.?\d*[TBMK]?)/g,
    '<span class="macro-hl macro-hl--num">$$1</span>'
  );
  // Highlight ratios like 39.4x
  html = html.replace(
    /(\d+\.?\d*)x\b/g,
    '<span class="macro-hl macro-hl--num">$1x</span>'
  );
  // Signal words
  html = html.replace(
    /\b(OVERWEIGHT|UNDERWEIGHT|BUY|SELL|AVOID|BULLISH|BEARISH|HIGH|LOW|CRITICAL|WARNING|RISK-ON|RISK-OFF|STAGFLATION)\b/g,
    (m) => {
      const cls = ["OVERWEIGHT", "BUY", "BULLISH", "RISK-ON"].includes(m)
        ? "macro-hl--bull"
        : ["UNDERWEIGHT", "SELL", "AVOID", "BEARISH", "RISK-OFF", "STAGFLATION", "CRITICAL", "WARNING"].includes(m)
        ? "macro-hl--bear"
        : "macro-hl--neutral";
      return `<span class="macro-hl ${cls}">${m}</span>`;
    }
  );
  return html;
}

function sectionToHtml(body: string): string {
  let html = body
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/^####\s*(.+)$/gm, '<div class="macro-section__subhead">$1</div>')
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/^- (.+)$/gm, '<li class="macro-section__li">$1</li>')
    .replace(/(<li[^>]*>.*<\/li>\n?)+/g, '<ul class="macro-section__ul">$&</ul>')
    .replace(/\n{2,}/g, '</p><p class="macro-section__p">')
    .replace(/^/, '<p class="macro-section__p">')
    .replace(/$/, "</p>")
    .replace(/<p class="macro-section__p"><\/p>/g, "")
    .replace(/<p class="macro-section__p">(<div)/g, "$1")
    .replace(/(<\/div>)<\/p>/g, "$1")
    .replace(/<p class="macro-section__p">(<ul)/g, "$1")
    .replace(/(<\/ul>)<\/p>/g, "$1");

  html = highlightText(html);
  return html;
}

function SectionCard({ section }: { section: Section }) {
  const [expanded, setExpanded] = useState(true);
  const meta = getSectionMeta(section.title);
  const icon = ICON_MAP[meta.icon] ?? ICON_MAP.doc;

  return (
    <div
      className={`macro-section ${meta.priority ? "macro-section--priority" : ""}`}
      style={{ "--section-color": meta.color } as React.CSSProperties}
    >
      <button
        className="macro-section__header"
        onClick={() => setExpanded(!expanded)}
      >
        <span className="macro-section__icon">{icon}</span>
        <span className="macro-section__num">{section.number}</span>
        <span className="macro-section__title">{section.title}</span>
        <span className="macro-section__chevron">
          {expanded ? "\u25B4" : "\u25BE"}
        </span>
      </button>
      {expanded && (
        <div
          className="macro-section__body"
          dangerouslySetInnerHTML={{ __html: sectionToHtml(section.body) }}
        />
      )}
    </div>
  );
}

export default function MacroAnalysisPanel({ analysis, model, date, snapshot }: Props) {
  const sections = parseSections(analysis);

  // Extract positioning and risk sections for top-level summary
  const positioning = sections.find((s) => s.title.toUpperCase().includes("POSITIONING"));
  const risk = sections.find((s) => {
    const t = s.title.toUpperCase();
    return t.includes("RISK ASSESSMENT") || t.includes("CONVICTION");
  });
  const regime = sections.find((s) => s.title.toUpperCase().includes("REGIME") && s.number === 1);

  return (
    <div className="macro-analysis">
      {/* Header bar */}
      <div className="macro-analysis__header">
        <h2 className="macro-analysis__title">AI Macro Analysis</h2>
        {(model || date) && (
          <span className="macro-analysis__meta">
            {model && <span className="macro-analysis__model">{model}</span>}
            {date && <span className="macro-analysis__date">{date}</span>}
          </span>
        )}
      </div>

      {/* Quick-read summary cards */}
      <div className="macro-summary">
        {regime && (
          <QuickCard
            label="Regime"
            body={extractFirstSentence(regime.body)}
            color="#3b82f6"
          />
        )}
        {positioning && (
          <QuickCard
            label="Positioning"
            body={extractBullets(positioning.body)}
            color="#22c55e"
          />
        )}
        {risk && (
          <QuickCard
            label="Conviction & Risk"
            body={extractFirstSentence(risk.body)}
            color="#dc2626"
          />
        )}
      </div>

      {/* All sections */}
      <div className="macro-sections">
        {sections.map((s) => (
          <SectionCard key={s.number} section={s} />
        ))}
      </div>

      {/* Raw snapshot */}
      {snapshot && (
        <details className="macro-analysis__snapshot">
          <summary>View raw macro data sent to AI</summary>
          <pre className="macro-analysis__snapshot-pre">{snapshot}</pre>
        </details>
      )}
    </div>
  );
}

/* Helper: extract first sentence from section */
function extractFirstSentence(body: string): string {
  // Get text after any bold labels
  const clean = body.replace(/\*\*/g, "").replace(/\*/g, "");
  const lines = clean.split("\n").filter((l) => l.trim());
  if (!lines.length) return "";
  // Take first meaningful line
  const first = lines[0].trim();
  // Limit length
  return first.length > 200 ? first.slice(0, 200) + "..." : first;
}

/* Helper: extract bullet points from section */
function extractBullets(body: string): string {
  const bullets = body
    .split("\n")
    .filter((l) => l.trim().startsWith("- "))
    .slice(0, 5)
    .map((l) => l.trim());
  return bullets.join("\n") || extractFirstSentence(body);
}

function QuickCard({ label, body, color }: { label: string; body: string; color: string }) {
  // Render bullets if present
  const lines = body.split("\n").filter((l) => l.trim());
  const hasBullets = lines.some((l) => l.startsWith("- "));

  return (
    <div className="macro-quick" style={{ "--quick-color": color } as React.CSSProperties}>
      <span className="macro-quick__label">{label}</span>
      {hasBullets ? (
        <ul className="macro-quick__bullets">
          {lines.map((l, i) => (
            <li key={i}>{l.replace(/^-\s*/, "").replace(/\*\*/g, "").replace(/\*/g, "")}</li>
          ))}
        </ul>
      ) : (
        <p className="macro-quick__text">{body}</p>
      )}
    </div>
  );
}
