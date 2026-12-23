import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, errorMessage } from "../../api/client";
import { lostFoundApi } from "../../api/endpoints";
import { ANIMAL_TYPES, type AnimalType, type LostFoundType } from "../../api/types";
import { uploadFiles } from "../../api/upload";
import { useAuth } from "../../auth/AuthContext";
import { FilePicker } from "../../components/FilePicker";
import { LocationField } from "../../components/LocationField";
import { useToast } from "../../components/Toast";
import { Card, ErrorBox, Field, PageHeader, Select } from "../../components/ui";
import type { Position } from "../../hooks/useGeolocation";
import { todayIso } from "../../utils/format";

export function LostFoundCreate() {
  const { user } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [type, setType] = useState<LostFoundType | "">((params.get("type") as LostFoundType) === "FOUND" ? "FOUND" : "LOST");
  const [animal, setAnimal] = useState<AnimalType | "">("DOG");
  const [form, setForm] = useState({ animal_name: "", breed: "", colour: "", identifying_marks: "", description: "", location_description: "", incident_date: todayIso(), contact_details: user?.phone ?? "" });
  const [position, setPosition] = useState<Position | null>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [step, setStep] = useState<string | null>(null);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [k]: e.target.value });
  const lost = type === "LOST";

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (!position) errs.location = "Share the location";
    if (form.location_description.trim().length < 3) errs.location_description = "Describe the place (area, street, landmark)";
    if (!form.incident_date) errs.incident_date = "Choose the date";
    else if (form.incident_date > todayIso()) errs.incident_date = "The date can't be in the future";
    if (!files.length) errs.images = "Add at least one clear photo";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setError(null);
    try {
      setStep("Uploading photos…");
      const ids = await uploadFiles(files, "LOST_FOUND_IMAGE");
      setStep("Posting…");
      const r = await lostFoundApi.create({
        report_type: type,
        animal_type: animal,
        animal_name: form.animal_name.trim() || null,
        breed: form.breed.trim() || null,
        colour: form.colour.trim() || null,
        identifying_marks: form.identifying_marks.trim() || null,
        description: form.description.trim() || null,
        latitude: position!.latitude,
        longitude: position!.longitude,
        location_description: form.location_description.trim(),
        incident_date: form.incident_date,
        contact_details: form.contact_details.trim() || null,
        image_upload_ids: ids,
      });
      toast(`Posted as ${r.report_code}. We'll tell you if a similar animal is posted.`);
      navigate(`/lost-found/${r.id}`, { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.errors.length) setErrors(err.fieldErrors());
      setError(errorMessage(err));
    } finally {
      setStep(null);
    }
  };

  return (
    <>
      <PageHeader title={lost ? "Report a lost pet" : "Report a found animal"} subtitle="Clear photos help the automatic matching for dogs and cats." />
      <form className="grid-2 align-start" onSubmit={submit} noValidate>
        <div className="stack">
          <Card title="The animal">
            <div className="grid-2">
              <Field label="Post type">
                <Select value={type} onChange={setType} options={["LOST", "FOUND"] as const} />
              </Field>
              <Field label="Animal">
                <Select value={animal} onChange={setAnimal} options={ANIMAL_TYPES} />
              </Field>
            </div>
            <div className="grid-2">
              <Field label={lost ? "Name" : "Name (if known, e.g. from a collar)"} error={errors.animal_name}>
                <input value={form.animal_name} onChange={set("animal_name")} maxLength={100} />
              </Field>
              <Field label="Breed" error={errors.breed}>
                <input value={form.breed} onChange={set("breed")} maxLength={100} placeholder="e.g. Indie, Labrador" />
              </Field>
            </div>
            <Field label="Colour" error={errors.colour}>
              <input value={form.colour} onChange={set("colour")} maxLength={100} />
            </Field>
            <Field label="Identifying marks" error={errors.identifying_marks} hint="Collar, scars, spots, a limp…">
              <input value={form.identifying_marks} onChange={set("identifying_marks")} maxLength={500} />
            </Field>
            <Field label="Description" error={errors.description}>
              <textarea rows={3} value={form.description} onChange={set("description")} maxLength={2000} />
            </Field>
          </Card>
          <Card title="Photos">
            <FilePicker files={files} onChange={setFiles} purpose="LOST_FOUND_IMAGE" max={5} label="Add photo" />
            {errors.images && <p className="field-msg">{errors.images}</p>}
          </Card>
        </div>
        <div className="stack">
          <Card title={lost ? "Where and when was it lost?" : "Where and when was it found?"}>
            <p className="muted small mb">Share your location from the place, or as close to it as you can.</p>
            <LocationField value={position} onChange={setPosition} />
            {errors.location && <p className="field-msg">{errors.location}</p>}
            <Field label="Place description" error={errors.location_description}>
              <input value={form.location_description} onChange={set("location_description")} maxLength={255} placeholder="e.g. Indiranagar 12th Main, near the park" />
            </Field>
            <Field label="Date" error={errors.incident_date}>
              <input type="date" value={form.incident_date} max={todayIso()} onChange={set("incident_date")} />
            </Field>
            <Field label="Contact details" error={errors.contact_details} hint="Shown to everyone who opens this post">
              <input value={form.contact_details} onChange={set("contact_details")} maxLength={255} />
            </Field>
          </Card>
          <ErrorBox error={error} />
          <button className={`btn btn-lg btn-block ${lost ? "btn-danger" : "btn-success"}`} disabled={!!step}>
            {step ?? (lost ? "Post lost pet" : "Post found animal")}
          </button>
        </div>
      </form>
    </>
  );
}
