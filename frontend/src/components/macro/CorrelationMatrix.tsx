import { useState } from "react";
import type { CorrelationData, CorrelationDivergence } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";
import "./CorrelationMatrix.css";

interface Props {
  data: CorrelationData;
}

const ASSET_LABELS: Record<string, string> = {
  SPX: "S&P 500",
  NDX: "NASDAQ",
  STOXX50: "Stoxx 50",
  NIKKEI: "Nikkei",
  OMX30: "OMX 30",
  TSX: "TSX",
  UST: "10Y Yield",
  VIX: "VIX",
  DXY: "Dollar",
  GOLD: "Gold",
  SILVER: "Silver",
  COPPER: "Copper",
  WTI: "WTI",
  BRENT: "Brent",
  NATGAS: "Nat Gas",
};

const CATEGORY_COLORS: Record<string, string> = {
  Equities: "var(--accent-blue)",
  Macro: "var(--amber)",
  Metals: "#c084fc",
  Energy: "var(--green-bright)",
};

const REGIME_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  STABLE: "green",
  COMPLACENT: "light-green",
  STRESSED: "amber",
  TRANSITIONING: "amber",
  UNSTABLE: "red",
};

const SEVERITY_VARIANT: Record<string, "green" | "amber" | "red" | "neutral"> = {
  MEDIUM: "amber",
  HIGH: "red",
  REGIME_SHIFT: "red",
};

function corrColor(v: number | null): string {
  if (v === null) return "transparent";
  const base = { r: 28, g: 33, b: 40 };
  if (v >= 0) {
    const t = Math.min(v, 1);
    return `rgb(${base.r + Math.round(t * 180)}, ${base.g + Math.round(t * 20)}, ${base.b + Math.round(t * 10)})`;
  } else {
    const t = Math.min(Math.abs(v), 1);
    return `rgb(${base.r + Math.round(t * 10)}, ${base.g + Math.round(t * 40)}, ${base.b + Math.round(t * 190)})`;
  }
}

function corrTextColor(v: number | null): string {
  if (v === null) return "var(--text-muted)";
  return Math.abs(v) > 0.4 ? "#e6edf3" : "var(--text-secondary)";
}

/** Find which category an asset belongs to */
function assetCategory(asset: string, categories: Record<string, string[]>): string | null {
  for (const [cat, assets] of Object.entries(categories)) {
    if (assets.includes(asset)) return cat;
  }
  return null;
}

/** Check if this asset is the first in its category (for separator rendering) */
function isCategoryStart(asset: string, index: number, assets: string[], categories: Record<string, string[]>): boolean {
  if (index === 0) return true;
  const prevCat = assetCategory(assets[index - 1], categories);
  const curCat = assetCategory(asset, categories);
  return curCat !== prevCat;
}

export default function CorrelationMatrix({ data }: Props) {
  const [window, setWindow] = useState<"30d" | "90d">("30d");

  if (data.error) return null;

  const matrix = window === "30d" ? data.matrix_30d : data.matrix_90d;
  const assets = data.assets;
  const categories = data.categories ?? {};

  return (
    <div className="macro-card">
      <div className="macro-card__header">
        <h4 className="macro-card__title">Cross-Asset Correlations</h4>
        <MetricBadge
          label={data.regime.regime}
          variant={REGIME_VARIANT[data.regime.regime] ?? "neutral"}
        />
      </div>
      <p className="corr__regime-desc">{data.regime.description}</p>

      {/* Category legend */}
      <div className="corr__legend">
        {Object.entries(categories).map(([cat, catAssets]) => (
          <span key={cat} className="corr__legend-item">
            <span
              className="corr__legend-dot"
              style={{ background: CATEGORY_COLORS[cat] ?? "var(--text-muted)" }}
            />
            {cat} ({catAssets.length})
          </span>
        ))}
      </div>

      {/* Window toggle */}
      <div className="corr__toggle">
        <button
          className={`corr__toggle-btn ${window === "30d" ? "corr__toggle-btn--active" : ""}`}
          onClick={() => setWindow("30d")}
        >
          30-Day
        </button>
        <button
          className={`corr__toggle-btn ${window === "90d" ? "corr__toggle-btn--active" : ""}`}
          onClick={() => setWindow("90d")}
        >
          90-Day
        </button>
      </div>

      {/* Heatmap */}
      <div className="corr__heatmap-wrapper">
        <table className="corr__heatmap">
          <thead>
            <tr>
              <th />
              {assets.map((a, i) => {
                const cat = assetCategory(a, categories);
                const isStart = isCategoryStart(a, i, assets, categories);
                return (
                  <th
                    key={a}
                    className={`corr__header ${isStart ? "corr__header--cat-start" : ""}`}
                    style={isStart && cat ? { borderLeftColor: CATEGORY_COLORS[cat] } : undefined}
                  >
                    {ASSET_LABELS[a] ?? a}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {assets.map((row, ri) => {
              const rowCat = assetCategory(row, categories);
              const rowIsStart = isCategoryStart(row, ri, assets, categories);
              return (
                <tr
                  key={row}
                  className={rowIsStart ? "corr__row--cat-start" : ""}
                >
                  <td
                    className="corr__row-label"
                    style={rowCat ? { borderLeftColor: CATEGORY_COLORS[rowCat], borderLeftWidth: 3, borderLeftStyle: "solid" } : undefined}
                  >
                    {ASSET_LABELS[row] ?? row}
                  </td>
                  {assets.map((col, ci) => {
                    const v = matrix[row]?.[col] ?? null;
                    const colIsStart = isCategoryStart(col, ci, assets, categories);
                    return (
                      <td
                        key={col}
                        className={`corr__cell ${colIsStart ? "corr__cell--cat-start" : ""}`}
                        style={{
                          background: row === col ? "var(--bg-hover)" : corrColor(v),
                          color: row === col ? "var(--text-muted)" : corrTextColor(v),
                        }}
                        title={`${ASSET_LABELS[row] ?? row} / ${ASSET_LABELS[col] ?? col}: ${v !== null ? v.toFixed(2) : "—"}`}
                      >
                        {row === col ? "—" : v !== null ? v.toFixed(2) : "—"}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Divergences */}
      {data.divergences.length > 0 && (
        <div className="corr__divergences">
          <h4 className="corr__div-title">
            Correlation Divergences ({data.divergences.length})
          </h4>
          {data.divergences.map((d, i) => (
            <DivergenceCard key={i} divergence={d} />
          ))}
        </div>
      )}
    </div>
  );
}

function DivergenceCard({ divergence: d }: { divergence: CorrelationDivergence }) {
  return (
    <div className="corr__div-card">
      <div className="corr__div-header">
        <span className="corr__div-pair">{d.pair}</span>
        <MetricBadge
          label={d.severity.replace("_", " ")}
          variant={SEVERITY_VARIANT[d.severity] ?? "neutral"}
        />
      </div>
      <div className="corr__div-stats">
        <span>30d: <strong>{d.correlation_30d.toFixed(2)}</strong></span>
        <span>90d: <strong>{d.correlation_90d != null ? d.correlation_90d.toFixed(2) : "—"}</strong></span>
        <span>Normal: <strong>{d.normal.toFixed(2)}</strong></span>
        <span>Dev: <strong style={{ color: Math.abs(d.deviation) >= 0.5 ? "var(--red)" : "var(--amber)" }}>
          {d.deviation > 0 ? "+" : ""}{d.deviation.toFixed(2)}
        </strong></span>
      </div>
      <p className="corr__div-interpretation">{d.interpretation}</p>
    </div>
  );
}
