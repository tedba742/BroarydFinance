import type { IndexData } from "../../types/index";
import IndexCard from "./IndexCard";
import "./IndexGrid.css";

interface Props {
  indices: IndexData[];
}

export default function IndexGrid({ indices }: Props) {
  return (
    <div className="index-grid">
      {indices.map((idx) => (
        <IndexCard key={idx.ticker} index={idx} />
      ))}
    </div>
  );
}
