import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, errorMessage } from "../../api/client";
import { emergencyApi } from "../../api/endpoints";
import { ANIMAL_TYPES, EMERGENCY_TYPES, type AnimalType, type EmergencyType } from "../../api/types";
import { uploadFiles } from "../../api/upload";
import { useAuth } from "../../auth/AuthContext";
import { FilePicker } from "../../components/FilePicker";
import { LocationField } from "../../components/LocationField";
import { useToast } from "../../components/Toast";
import { Card, ErrorBox, Field, PageHeader, Select } from "../../components/ui";
import type { Position } from "../../hooks/useGeolocation";
import { phoneProblem } from "../auth/AuthShell";

export function ReportEmergency() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [animalType, setAnimalType] = useState<AnimalType | "">("DOG");
  const [emergencyType, setEmergencyType] = useState<EmergencyType | "">("INJURED");
  const [description, setDescription] = useState("");
  const [address, setAddress] = useState("");
  const [phone, setPhone] = useState(user?.phone ?? "");
  const [position, setPosition] = useState<Position | null>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [step, setStep] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (!animalType) errs.animal_type = "Choose the animal";
    if (!emergencyType) errs.emergency_type = "Choose what happened";
    if (!position) errs.location = "Share your location so rescuers can find the animal";
    if (address.trim().length < 3) errs.address = "Describe where the animal is (street, landmark)";
    const pp = phoneProblem(phone);
    if (pp) errs.contact_phone = pp;
    if (!files.length) errs.images = "Add at least one photo of the animal";
    setErrors(errs);
    if (Object.keys(errs).length) return;

    setError(null);
    try {
      setStep(`Uploading ${files.length} photo${files.length > 1 ? "s" : ""}…`);
      const ids = await uploadFiles(files, "EMERGENCY_IMAGE");
      setStep("Sending report…");
      const report = await emergencyApi.create({
        animal_type: animalType,
        emergency_type: emergencyType,
        description: description.trim() || null,
        latitude: position!.latitude,
        longitude: position!.longitude,
        address: address.trim(),
        contact_phone: phone.trim() || null,
        image_upload_ids: ids,
      });
      toast(`Report ${report.report_code} sent. Nearby rescuers are being alerted.`);
      navigate(`/emergencies/${report.id}`, { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.errors.length) setErrors(err.fieldErrors());
      setError(errorMessage(err));
    } finally {
      setStep(null);
    }
  };

  return (
    <>
      <PageHeader title="Report an animal emergency" subtitle="Nearby volunteer rescuers are alerted as soon as you send this report." />
      <form onSubmit={submit} className="grid-2 align-start" noValidate>
        <div className="stack">
          <Card title="1. What happened?">
            <div className="grid-2">
              <Field label="Animal" error={errors.animal_type}>
                <Select value={animalType} onChange={setAnimalType} options={ANIMAL_TYPES} />
              </Field>
              <Field label="Situation" error={errors.emergency_type}>
                <Select value={emergencyType} onChange={setEmergencyType} options={EMERGENCY_TYPES} />
              </Field>
            </div>
            <Field label="Description (optional)" error={errors.description} hint="What you can see, and how the animal is behaving">
              <textarea rows={4} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} />
            </Field>
          </Card>
          <Card title="2. Photos">
            <FilePicker files={files} onChange={setFiles} purpose="EMERGENCY_IMAGE" max={5} label="Add photo" />
            {errors.images && <p className="field-msg">{errors.images}</p>}
          </Card>
        </div>
        <div className="stack">
          <Card title="3. Where is the animal?">
            <LocationField value={position} onChange={setPosition} />
            {errors.location && <p className="field-msg">{errors.location}</p>}
            <Field label="Address / landmark" error={errors.address}>
              <input value={address} onChange={(e) => setAddress(e.target.value)} maxLength={255} placeholder="e.g. Near the bus stop, MG Road" />
            </Field>
            <Field label="Contact phone (optional)" error={errors.contact_phone} hint="Shared only with the rescuer who takes the case">
              <input type="tel" value={phone} onChange={(e) => setPhone(e.target.value)} />
            </Field>
          </Card>
          <div className="callout">
            <strong>Stay safe.</strong> Keep a safe distance from injured or frightened animals and from traffic. Don't give
            food, water or medicines unless a vet tells you to.
          </div>
          <ErrorBox error={error} />
          <button className="btn btn-danger btn-lg btn-block" disabled={!!step}>
            {step ?? "🚨 Send emergency report"}
          </button>
        </div>
      </form>
    </>
  );
}
