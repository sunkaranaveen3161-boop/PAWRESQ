import { Link } from "react-router-dom";
import type { LostFoundSummary } from "../../api/types";
import { Badge } from "../../components/ui";
import { formatDate, formatKm, label } from "../../utils/format";

export function LostFoundCard({ r }: { r: LostFoundSummary }) {
  return (
    <Link to={`/lost-found/${r.id}`} className="lf-card">
      <div className="lf-thumb">
        {r.thumbnail ? <img src={r.thumbnail.url} alt="" loading="lazy" /> : <span aria-hidden>🐾</span>}
        <span className={`lf-tag lf-${r.report_type.toLowerCase()}`}>{r.report_type}</span>
      </div>
      <div className="lf-body">
        <div className="row between">
          <strong>{r.animal_name || label(r.animal_type)}</strong>
          {r.status !== "ACTIVE" && <Badge value={r.status} />}
        </div>
        <div className="muted small">
          {label(r.animal_type)}{r.breed ? ` · ${r.breed}` : ""}{r.colour ? ` · ${r.colour}` : ""}
        </div>
        <div className="small lf-place">📍 {r.location_description}</div>
        <div className="row between small muted">
          <span>{r.report_type === "LOST" ? "Lost" : "Found"} {formatDate(r.incident_date)}</span>
          {r.distance_km != null && <span>{formatKm(r.distance_km)}</span>}
        </div>
      </div>
    </Link>
  );
}
