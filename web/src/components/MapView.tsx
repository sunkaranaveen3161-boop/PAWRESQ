// OpenStreetMap via Leaflet. Points are circle markers (no image assets needed).
import "leaflet/dist/leaflet.css";
import { useEffect, type ReactNode } from "react";
import { Circle, CircleMarker, MapContainer, Popup, TileLayer, useMap } from "react-leaflet";
import type { LatLngBoundsExpression } from "leaflet";

export interface MapPoint {
  id: string | number;
  lat: number;
  lng: number;
  color?: string;
  popup?: ReactNode;
  size?: number;
}

const DEFAULT_CENTER: [number, number] = [17.385, 78.4867]; // India (Hyderabad) when there are no points

function FitBounds({ points, radiusKm, center }: { points: MapPoint[]; radiusKm?: number; center?: [number, number] }) {
  const map = useMap();
  // Recalculate the map size when its container changes (cards, tabs, window resizes).
  useEffect(() => {
    const ro = new ResizeObserver(() => map.invalidateSize());
    ro.observe(map.getContainer());
    return () => ro.disconnect();
  }, [map]);
  useEffect(() => {
    if (center && radiusKm) {
      const dLat = radiusKm / 111;
      const dLng = radiusKm / (111 * Math.cos((center[0] * Math.PI) / 180));
      map.fitBounds([[center[0] - dLat, center[1] - dLng], [center[0] + dLat, center[1] + dLng]]);
      return;
    }
    if (points.length === 1) {
      map.setView([points[0].lat, points[0].lng], 15);
    } else if (points.length > 1) {
      const bounds: LatLngBoundsExpression = points.map((p) => [p.lat, p.lng] as [number, number]);
      map.fitBounds(bounds, { padding: [30, 30], maxZoom: 15 });
    }
  }, [map, points, radiusKm, center]);
  return null;
}

export function MapView({
  points, height = 320, center, radiusKm,
}: {
  points: MapPoint[];
  height?: number;
  center?: [number, number];
  radiusKm?: number;
}) {
  const start: [number, number] = center ?? (points[0] ? [points[0].lat, points[0].lng] : DEFAULT_CENTER);
  return (
    <div className="map" style={{ height }}>
      <MapContainer center={start} zoom={points.length ? 13 : 5} scrollWheelZoom style={{ height: "100%", width: "100%" }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {center && radiusKm && (
          <Circle center={center} radius={radiusKm * 1000} pathOptions={{ color: "#0f766e", weight: 1, fillOpacity: 0.05 }} />
        )}
        {points.map((p) => (
          <CircleMarker
            key={p.id}
            center={[p.lat, p.lng]}
            radius={p.size ?? 9}
            pathOptions={{ color: "#fff", weight: 2, fillColor: p.color ?? "#0f766e", fillOpacity: 0.95 }}
          >
            {p.popup && <Popup>{p.popup}</Popup>}
          </CircleMarker>
        ))}
        <FitBounds points={points} radiusKm={radiusKm} center={center} />
      </MapContainer>
    </div>
  );
}

export const STATUS_COLORS: Record<string, string> = {
  SUBMITTED: "#6366f1",
  AWAITING_RESCUER: "#d97706",
  UNDER_REVIEW: "#dc2626",
  ASSIGNED: "#2563eb",
  ACCEPTED: "#2563eb",
  ON_THE_WAY: "#0891b2",
  RESCUED: "#16a34a",
  UNABLE_TO_RESCUE: "#9f1239",
  CLOSED: "#64748b",
  LOST: "#dc2626",
  FOUND: "#16a34a",
};
