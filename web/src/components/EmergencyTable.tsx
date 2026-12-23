import { useNavigate } from "react-router-dom";
import type { EmergencySummary } from "../api/types";
import { EMERGENCY_STATUS_LABEL, label, timeAgo, formatDateTime } from "../utils/format";
import { Badge } from "./ui";

export function EmergencyTable({ items, extra }: { items: EmergencySummary[]; extra?: (e: EmergencySummary) => React.ReactNode }) {
  const navigate = useNavigate();
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Case</th>
            <th>Animal</th>
            <th>Situation</th>
            <th>Location</th>
            <th>Status</th>
            <th>Reported</th>
            {extra && <th />}
          </tr>
        </thead>
        <tbody>
          {items.map((e) => (
            <tr key={e.id} className="clickable" onClick={() => navigate(`/emergencies/${e.id}`)}>
              <td className="nowrap"><strong>{e.report_code}</strong></td>
              <td>{label(e.animal_type)}</td>
              <td>{label(e.emergency_type)}</td>
              <td className="truncate" title={e.address}>{e.address}</td>
              <td><Badge value={e.status} text={EMERGENCY_STATUS_LABEL[e.status]} /></td>
              <td title={formatDateTime(e.created_at)}>{timeAgo(e.created_at)}</td>
              {extra && <td onClick={(ev) => ev.stopPropagation()}>{extra(e)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
