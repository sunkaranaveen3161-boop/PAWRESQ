// Current-location capture for reports (browser GPS). Manual map picking is out of scope.
import { useGeolocation, type Position } from "../hooks/useGeolocation";
import { MapView } from "./MapView";

export function LocationField({ value, onChange }: { value: Position | null; onChange: (p: Position) => void }) {
  const { error, locating, locate } = useGeolocation();
  const use = async () => {
    const p = await locate();
    if (p) onChange(p);
  };
  return (
    <div className="location-field">
      <div className="row gap">
        <button type="button" className="btn btn-secondary" onClick={use} disabled={locating}>
          📍 {locating ? "Getting location…" : value ? "Update my location" : "Use my current location"}
        </button>
        {value && (
          <span className="muted small">
            {value.latitude.toFixed(5)}, {value.longitude.toFixed(5)} (±{Math.round(value.accuracy)} m)
          </span>
        )}
      </div>
      {error && <p className="field-msg">{error}</p>}
      {value && (
        <div className="mt">
          <MapView points={[{ id: "me", lat: value.latitude, lng: value.longitude, color: "#dc2626" }]} height={220} />
        </div>
      )}
    </div>
  );
}
