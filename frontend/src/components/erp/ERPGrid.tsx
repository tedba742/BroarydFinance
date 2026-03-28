import type { ERPDataPoint } from "../../types/erp";
import ERPPanel from "./ERPPanel";
import "./ERPGrid.css";

interface Props {
  data: ERPDataPoint[];
}

export default function ERPGrid({ data }: Props) {
  return (
    <div className="erp-grid">
      {data.map((d) => (
        <ERPPanel key={`${d.country}-${d.index_name}`} data={d} />
      ))}
    </div>
  );
}
