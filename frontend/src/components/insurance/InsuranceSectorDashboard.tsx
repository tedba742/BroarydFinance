import type { InsuranceMacroContext, InsuranceSectorDashboard } from "../../api/insurance";

interface Props {
  sector?: InsuranceSectorDashboard;
  macro?: InsuranceMacroContext;
}

const fmtCR = (v: number | null | undefined) =>
  v == null ? "—" : `${v.toFixed(1)}%`;

export default function InsuranceSectorDashboardPanel({ sector, macro }: Props) {
  if (!sector) return null;
  if (sector.error) return <div className="ins-dashboard">Sector data error: {sector.error}</div>;

  return (
    <div className="ins-dashboard">
      <div style={{ fontSize: 14, color: "var(--text-secondary)" }}>
        Sector dashboard — <span style={{ color: "var(--text-muted)" }}>{sector.n_companies} curated insurers</span>
      </div>

      <div className="ins-dashboard__row">
        <div className="ins-stat">
          <div className="ins-stat__label">Avg Combined Ratio</div>
          <div className="ins-stat__value">{fmtCR(sector.avg_combined_ratio)}</div>
          <div className="ins-stat__sub">Median {fmtCR(sector.median_combined_ratio)}</div>
        </div>
        <div className="ins-stat">
          <div className="ins-stat__label">Best CR</div>
          <div className="ins-stat__value" style={{ color: "var(--green-bright)" }}>
            {fmtCR(sector.best_combined_ratio)}
          </div>
          <div className="ins-stat__sub">{sector.leaderboard[0]?.name}</div>
        </div>
        <div className="ins-stat">
          <div className="ins-stat__label">Worst CR</div>
          <div className="ins-stat__value" style={{ color: "var(--amber)" }}>
            {fmtCR(sector.worst_combined_ratio)}
          </div>
          <div className="ins-stat__sub">{sector.leaderboard[sector.leaderboard.length - 1]?.name}</div>
        </div>
      </div>

      <div className={`ins-cycle ins-cycle--${sector.cycle_signal}`}>
        <span className="ins-cycle__signal">{sector.cycle_signal} MARKET</span>
        {sector.cycle_description}
      </div>

      <div style={{ marginTop: 14 }}>
        <div className="ins-stat__label">Combined ratio by type</div>
        <div className="ins-by-type">
          {Object.entries(sector.by_type).map(([t, v]) => (
            <div key={t} className="ins-type-pill">
              {t}: {fmtCR(v.avg_cr)} <span style={{ opacity: 0.6 }}>(n={v.n})</span>
            </div>
          ))}
        </div>
      </div>

      {macro && !macro.error && (
        <div style={{ marginTop: 18, paddingTop: 14, borderTop: "1px solid var(--border)" }}>
          <div className="ins-stat__label">Macro context</div>
          <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 6, lineHeight: 1.6 }}>
            Regime <strong style={{ color: "var(--text-primary)" }}>{macro.regime ?? "—"}</strong>
            {" · "}VIX {macro.vix ?? "—"}
            {" · "}HY spread {macro.hy_spread ?? "—"}%
            {" · "}10Y {macro.ust_10y ?? "—"}%
            {" · "}2Y/10Y {macro.yield_curve_2y10y ?? "—"}%
          </div>
          {macro.insurance_tilts && macro.insurance_tilts.length > 0 && (
            <ul className="ins-macro-tilts">
              {macro.insurance_tilts.map((t, i) => <li key={i}>{t}</li>)}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
