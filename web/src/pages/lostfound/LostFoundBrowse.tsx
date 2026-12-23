import { useState } from "react";
import { Link } from "react-router-dom";
import { lostFoundApi } from "../../api/endpoints";
import { ANIMAL_TYPES, type AnimalType, type LostFoundStatus, type LostFoundType } from "../../api/types";
import { MapView, STATUS_COLORS } from "../../components/MapView";
import { Empty, ErrorBox, PageHeader, Pagination, Select, Spinner, Tabs } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useGeolocation } from "../../hooks/useGeolocation";
import { label } from "../../utils/format";
import { LostFoundCard } from "./LostFoundCard";

const PAGE_SIZE = 12;

export function LostFoundBrowse() {
  const [type, setType] = useState<LostFoundType | "">("");
  const [animal, setAnimal] = useState<AnimalType | "">("");
  const [status, setStatus] = useState<LostFoundStatus | "">("ACTIVE");
  const [breed, setBreed] = useState("");
  const [colour, setColour] = useState("");
  const [applied, setApplied] = useState({ breed: "", colour: "" });
  const [near, setNear] = useState(false);
  const [radius, setRadius] = useState(10);
  const [page, setPage] = useState(1);
  const [view, setView] = useState<"grid" | "map">("grid");
  const geo = useGeolocation();
  const pos = near ? geo.position : null;

  const { data, error, loading, reload } = useAsync(
    () =>
      lostFoundApi.search({
        report_type: type, animal_type: animal, status, breed: applied.breed, colour: applied.colour,
        lat: pos?.latitude, lng: pos?.longitude, radius_km: pos ? radius : undefined, page, page_size: PAGE_SIZE,
      }),
    [type, animal, status, applied, pos?.latitude, pos?.longitude, radius, page],
  );

  const toggleNear = async () => {
    if (near) return setNear(false);
    const p = geo.position ?? (await geo.locate());
    if (p) {
      setNear(true);
      setPage(1);
    }
  };

  return (
    <>
      <PageHeader
        title="Lost & Found"
        subtitle="Search lost and found animals. Photos of dogs and cats are matched automatically."
        actions={
          <>
            <Link to="/lost-found/mine" className="btn btn-ghost">My posts</Link>
            <Link to="/lost-found/new?type=LOST" className="btn btn-danger">I lost a pet</Link>
            <Link to="/lost-found/new?type=FOUND" className="btn btn-success">I found an animal</Link>
          </>
        }
      />
      <div className="filters">
        <Select value={type} onChange={(v) => { setType(v); setPage(1); }} options={["LOST", "FOUND"] as const} placeholder="Lost and found" />
        <Select value={animal} onChange={(v) => { setAnimal(v); setPage(1); }} options={ANIMAL_TYPES} placeholder="All animals" />
        <Select value={status} onChange={(v) => { setStatus(v); setPage(1); }} options={["ACTIVE", "REUNITED", "RESOLVED"] as const} placeholder="Any status" />
        <form className="search" onSubmit={(e) => { e.preventDefault(); setApplied({ breed: breed.trim(), colour: colour.trim() }); setPage(1); }}>
          <input placeholder="Breed" value={breed} onChange={(e) => setBreed(e.target.value)} />
          <input placeholder="Colour" value={colour} onChange={(e) => setColour(e.target.value)} />
          <button className="btn btn-secondary">Filter</button>
        </form>
        <button className={`btn ${near ? "btn-primary" : "btn-ghost"}`} onClick={toggleNear} disabled={geo.locating}>
          📍 {geo.locating ? "Locating…" : near ? "Near me ✓" : "Near me"}
        </button>
        {near && (
          <select value={radius} onChange={(e) => { setRadius(Number(e.target.value)); setPage(1); }}>
            {[2, 5, 10, 25, 50, 100].map((r) => <option key={r} value={r}>{r} km</option>)}
          </select>
        )}
        <Tabs<"grid" | "map"> tabs={[{ id: "grid", text: "Cards" }, { id: "map", text: "Map" }]} active={view} onChange={setView} />
      </div>
      {geo.error && <ErrorBox error={geo.error} />}
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? (
        <Spinner />
      ) : !data || data.items.length === 0 ? (
        <Empty title="No posts match your search" />
      ) : view === "grid" ? (
        <div className="lf-grid">{data.items.map((r) => <LostFoundCard key={r.id} r={r} />)}</div>
      ) : (
        <MapView
          height={520}
          center={pos ? [pos.latitude, pos.longitude] : undefined}
          radiusKm={pos ? radius : undefined}
          points={data.items.map((r) => ({
            id: r.id,
            lat: r.latitude,
            lng: r.longitude,
            color: STATUS_COLORS[r.report_type],
            popup: (
              <div>
                <strong>{r.report_type}: {r.animal_name || label(r.animal_type)}</strong><br />
                {r.location_description}<br />
                <Link to={`/lost-found/${r.id}`}>Open</Link>
              </div>
            ),
          }))}
        />
      )}
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />}
    </>
  );
}
