import type { InsuranceCompany, InsuranceLeaderboardEntry } from "../../api/insurance";

interface Props {
  leaderboard: InsuranceLeaderboardEntry[];
  universe: InsuranceCompany[];
  selected?: string;
  refreshing: Set<string>;
  onSelect: (ticker: string) => void;
  onRefresh: (ticker: string) => void;
}

const crClass = (cr: number) => {
  if (cr < 85) return "ins-leaderboard__cr ins-leaderboard__cr--good";
  if (cr < 90) return "ins-leaderboard__cr ins-leaderboard__cr--firm";
  if (cr < 100) return "ins-leaderboard__cr ins-leaderboard__cr--ok";
  return "ins-leaderboard__cr ins-leaderboard__cr--bad";
};

const confidenceColor = (c?: string) => {
  if (c === "HIGH") return "var(--green-bright)";
  if (c === "MEDIUM") return "var(--amber)";
  if (c === "LOW") return "var(--red)";
  return "var(--text-muted)";
};

export default function InsuranceLeaderboard({
  leaderboard, universe, selected, refreshing, onSelect, onRefresh,
}: Props) {
  const byTicker = new Map(universe.map((c) => [c.ticker, c]));

  return (
    <table className="ins-leaderboard">
      <thead>
        <tr>
          <th>Company</th>
          <th>Ticker</th>
          <th>Country</th>
          <th>Type</th>
          <th style={{ textAlign: "right" }}>CR</th>
          <th style={{ textAlign: "right" }}>ROE</th>
          <th>Refreshed</th>
          <th>Notes</th>
          <th style={{ textAlign: "right" }}></th>
        </tr>
      </thead>
      <tbody>
        {leaderboard.map((c) => {
          const meta = byTicker.get(c.ticker);
          const isEdgar = meta?.edgar_eligible;
          const isRefreshing = refreshing.has(c.ticker);
          const period = meta?.combined_ratio_period;
          const refreshedAt = meta?.last_refreshed_at;
          const conf = meta?.last_refresh_confidence;
          return (
            <tr
              key={c.ticker}
              className={selected === c.ticker ? "is-selected" : ""}
              onClick={() => onSelect(c.ticker)}
            >
              <td style={{ color: "var(--text-primary)" }}>
                {c.name}
                {isEdgar && <span className="ins-tag ins-tag--edgar">EDGAR</span>}
              </td>
              <td>{c.ticker}</td>
              <td>{c.country}</td>
              <td>
                {c.type}
                {c.subtype && <span style={{ color: "var(--text-muted)" }}> · {c.subtype}</span>}
              </td>
              <td style={{ textAlign: "right" }}>
                <span className={crClass(c.combined_ratio)}>{c.combined_ratio.toFixed(1)}%</span>
                {period && <div style={{ fontSize: 10, color: "var(--text-muted)" }}>{period}</div>}
              </td>
              <td style={{ textAlign: "right" }}>
                {c.roe != null ? `${c.roe.toFixed(1)}%` : "—"}
              </td>
              <td style={{ fontSize: 11, color: "var(--text-muted)" }}>
                {refreshedAt ? (
                  <>
                    {refreshedAt}
                    {conf && (
                      <div style={{ fontSize: 10, color: confidenceColor(conf) }}>
                        {conf}
                      </div>
                    )}
                  </>
                ) : (
                  <span style={{ opacity: 0.5 }}>seeded</span>
                )}
              </td>
              <td style={{ fontSize: 12, color: "var(--text-muted)", maxWidth: 320 }}>{c.notes}</td>
              <td style={{ textAlign: "right" }}>
                <button
                  className="ins-button ins-button--icon"
                  title={`Refresh metrics for ${c.name}`}
                  onClick={(e) => { e.stopPropagation(); onRefresh(c.ticker); }}
                  disabled={isRefreshing}
                >
                  {isRefreshing ? "…" : "↻"}
                </button>
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
