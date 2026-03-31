import type { CycleData, AssetCycles, CycleInfo } from "../../api/macro";
import MetricBadge from "../shared/MetricBadge";
import "./MacroCards.css";
import "./CyclePanel.css";

interface Props {
  data: CycleData;
}

const PHASE_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  RISING: "green",
  BOTTOMING: "light-green",
  PEAKING: "amber",
  DECLINING: "red",
};

const ALIGNMENT_VARIANT: Record<string, "green" | "light-green" | "amber" | "red" | "neutral"> = {
  BULLISH_CONVERGENCE: "green",
  BEARISH_CONVERGENCE: "red",
  MIXED: "neutral",
  TRANSITIONING: "amber",
};

const PHASE_ICON: Record<string, string> = {
  RISING: "\u25B2",
  PEAKING: "\u25C0",
  DECLINING: "\u25BC",
  BOTTOMING: "\u25B6",
};

function phasePosition(phase: string): number {
  switch (phase) {
    case "BOTTOMING": return 0;
    case "RISING": return 25;
    case "PEAKING": return 50;
    case "DECLINING": return 75;
    default: return 50;
  }
}

function CycleRing({ phase, size = 48 }: { phase: string; size?: number }) {
  const pos = phasePosition(phase);
  const r = size / 2 - 4;
  const cx = size / 2;
  const cy = size / 2;
  const angle = (pos / 100) * 2 * Math.PI - Math.PI / 2;
  const dotX = cx + r * Math.cos(angle);
  const dotY = cy + r * Math.sin(angle);

  return (
    <svg width={size} height={size} className="cycle-ring">
      <circle cx={cx} cy={cy} r={r} fill="none" stroke="var(--border)" strokeWidth="2" />
      {/* Quadrant labels */}
      <text x={cx} y={6} textAnchor="middle" fontSize="6" fill="var(--text-muted)">Peak</text>
      <text x={cx} y={size - 2} textAnchor="middle" fontSize="6" fill="var(--text-muted)">Trough</text>
      {/* Phase arc - colored portion */}
      <circle
        cx={cx} cy={cy} r={r}
        fill="none"
        stroke={
          phase === "RISING" || phase === "BOTTOMING"
            ? "var(--green-bright)"
            : "var(--red)"
        }
        strokeWidth="2.5"
        strokeDasharray={`${(pos / 100) * 2 * Math.PI * r} ${2 * Math.PI * r}`}
        strokeDashoffset={Math.PI * r / 2}
        strokeLinecap="round"
      />
      {/* Current position dot */}
      <circle cx={dotX} cy={dotY} r="4" fill={
        phase === "RISING" || phase === "BOTTOMING"
          ? "var(--green-bright)"
          : "var(--red)"
      } />
    </svg>
  );
}

function CycleCard({ asset }: { asset: AssetCycles }) {
  const primary = asset.cycles[0];
  if (!primary) return null;

  return (
    <div className="cycle-card">
      <div className="cycle-card-header">
        <div className="cycle-card-name">{asset.label}</div>
        <MetricBadge
          label={asset.primary_phase}
          variant={PHASE_VARIANT[asset.primary_phase] || "neutral"}
        />
      </div>

      <div className="cycle-card-body">
        <CycleRing phase={asset.primary_phase} size={56} />
        <div className="cycle-card-info">
          <div className="cycle-primary">
            <span className="cycle-period">{primary.period_weeks}w</span> dominant cycle
          </div>
          {asset.days_to_turn != null && (
            <div className="cycle-turn">
              {PHASE_ICON[asset.primary_phase]} Next{" "}
              <strong>{asset.next_turn?.toLowerCase()}</strong> in ~{asset.days_to_turn}d
            </div>
          )}
        </div>
      </div>

      {/* Secondary cycles */}
      {asset.cycles.length > 1 && (
        <div className="cycle-secondary">
          {asset.cycles.slice(1).map((c, i) => (
            <span key={i} className="cycle-tag">
              {c.period_weeks}w {c.current_phase.toLowerCase()}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

export default function CyclePanel({ data }: Props) {
  return (
    <div className="cycle-panel">
      {/* Alignment badge */}
      <div className="cycle-alignment-row">
        <MetricBadge
          label={data.alignment.replace(/_/g, " ")}
          variant={ALIGNMENT_VARIANT[data.alignment] || "neutral"}
        />
        <span className="cycle-alignment-counts">
          {data.rising_count} rising / {data.declining_count} declining of {data.total_assets}
        </span>
      </div>
      <p className="cycle-alignment-desc">{data.alignment_description}</p>

      {/* Asset cycle cards */}
      <div className="cycle-grid">
        {data.assets.map((a) => (
          <CycleCard key={a.asset} asset={a} />
        ))}
      </div>
    </div>
  );
}
