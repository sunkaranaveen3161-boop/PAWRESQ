import { useEffect, useState } from "react";
import { errorMessage } from "../../api/client";
import { rescuerApi } from "../../api/endpoints";
import type { AnimalType } from "../../api/types";
import { useToast } from "../../components/Toast";
import { Badge, Card, ErrorBox, Field, KeyValue, PageHeader, Spinner } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { formatDateTime } from "../../utils/format";
import { AnimalTypeChecks } from "../auth/RegisterRescuer";

export function RescuerProfilePage() {
  const toast = useToast();
  const { data: p, error, loading, reload, setData } = useAsync(() => rescuerApi.profile(), []);
  const [types, setTypes] = useState<AnimalType[]>([]);
  const [experience, setExperience] = useState("");
  const [address, setAddress] = useState("");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!p) return;
    setTypes(p.supported_animal_types);
    setExperience(p.experience ?? "");
    setAddress(p.address ?? "");
  }, [p]);

  if (loading && !p) return <Spinner />;
  if (!p) return <ErrorBox error={error} onRetry={reload} />;

  const save = async () => {
    if (!types.length) return setFormError("Choose at least one animal type");
    setBusy(true);
    setFormError(null);
    try {
      setData(await rescuerApi.updateProfile({ supported_animal_types: types, experience: experience.trim() || null, address: address.trim() || null }));
      toast("Rescuer profile saved");
    } catch (e) {
      setFormError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Rescuer profile" subtitle="What admins and the dispatch system know about you" />
      <div className="grid-2 align-start">
        <Card title="Status">
          <KeyValue
            items={[
              ["Approval", <Badge value={p.approval_status} />],
              ...(p.rejection_note ? ([["Admin note", p.rejection_note]] as [string, string][]) : []),
              ["Availability", <Badge value={p.availability_status} />],
              ["Last location", p.latitude !== null ? `${p.latitude.toFixed(4)}, ${p.longitude!.toFixed(4)} · ${formatDateTime(p.last_location_updated_at)}` : "Not shared yet"],
              ["Registered", formatDateTime(p.created_at)],
            ]}
          />
          <p className="muted small mt">
            While you're available and this site is open, your location is shared every few minutes so nearby requests can
            reach you.
          </p>
        </Card>
        <Card title="Capabilities">
          <div className="stack">
            <Field label="Animals you can handle">
              <AnimalTypeChecks value={types} onChange={setTypes} />
            </Field>
            <Field label="Experience">
              <textarea rows={3} value={experience} onChange={(e) => setExperience(e.target.value)} maxLength={2000} />
            </Field>
            <Field label="Area / address">
              <input value={address} onChange={(e) => setAddress(e.target.value)} maxLength={255} />
            </Field>
            <ErrorBox error={formError} />
            <div>
              <button className="btn btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : "Save"}</button>
            </div>
          </div>
        </Card>
      </div>
    </>
  );
}
