import clsx from "clsx";
import "./MetricBadge.css";

interface Props {
  label: string;
  variant: "green" | "light-green" | "amber" | "red" | "neutral" | "blue";
}

export default function MetricBadge({ label, variant }: Props) {
  return <span className={clsx("badge", `badge--${variant}`)}>{label}</span>;
}
