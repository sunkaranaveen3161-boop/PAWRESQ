import { useEffect, useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ApiError, errorMessage } from "../../api/client";
import { animalsApi } from "../../api/endpoints";
import { ANIMAL_TYPES, GENDERS, type AnimalType, type Gender } from "../../api/types";
import { uploadFile } from "../../api/upload";
import { FilePicker } from "../../components/FilePicker";
import { useToast } from "../../components/Toast";
import { Card, ErrorBox, Field, PageHeader, Select, Spinner } from "../../components/ui";
import { todayIso } from "../../utils/format";

export function AnimalForm() {
  const params = useParams();
  const editId = params.id ? Number(params.id) : null;
  const navigate = useNavigate();
  const toast = useToast();
  const [loaded, setLoaded] = useState(!editId);
  const [type, setType] = useState<AnimalType | "">("DOG");
  const [gender, setGender] = useState<Gender | "">("UNKNOWN");
  const [form, setForm] = useState({ animal_name: "", breed: "", date_of_birth: "", estimated_age: "", colour: "", identifying_marks: "", general_notes: "" });
  const [photo, setPhoto] = useState<File[]>([]);
  const [currentPhoto, setCurrentPhoto] = useState<string | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [k]: e.target.value });

  useEffect(() => {
    if (!editId) return;
    animalsApi.get(editId).then((a) => {
      setType(a.animal_type);
      setGender(a.gender);
      setForm({
        animal_name: a.animal_name, breed: a.breed ?? "", date_of_birth: a.date_of_birth ?? "", estimated_age: a.estimated_age ?? "",
        colour: a.colour ?? "", identifying_marks: a.identifying_marks ?? "", general_notes: a.general_notes ?? "",
      });
      setCurrentPhoto(a.profile_photo?.url ?? null);
      setLoaded(true);
    }).catch((e) => setError(errorMessage(e)));
  }, [editId]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (!form.animal_name.trim()) errs.animal_name = "Enter a name";
    if (form.date_of_birth && form.date_of_birth > todayIso()) errs.date_of_birth = "Date of birth can't be in the future";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setError(null);
    try {
      let photoId: number | undefined;
      if (photo.length) {
        setBusy("Uploading photo…");
        photoId = await uploadFile(photo[0], "ANIMAL_PHOTO");
      }
      setBusy("Saving…");
      const body: Record<string, unknown> = {
        animal_name: form.animal_name.trim(),
        animal_type: type,
        gender: gender || "UNKNOWN",
        breed: form.breed.trim() || null,
        date_of_birth: form.date_of_birth || null,
        estimated_age: form.estimated_age.trim() || null,
        colour: form.colour.trim() || null,
        identifying_marks: form.identifying_marks.trim() || null,
        general_notes: form.general_notes.trim() || null,
      };
      if (photoId) body.profile_photo_upload_id = photoId;
      const a = editId ? await animalsApi.update(editId, body) : await animalsApi.create(body);
      toast(editId ? "Saved" : `${a.animal_name} added`);
      navigate(`/animals/${a.id}`, { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.errors.length) setErrors(err.fieldErrors());
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  if (!loaded) return error ? <ErrorBox error={error} /> : <Spinner />;

  return (
    <>
      <PageHeader title={editId ? `Edit ${form.animal_name}` : "Add an animal"} />
      <form onSubmit={submit} className="grid-2 align-start" noValidate>
        <Card title="Profile">
          <div className="stack">
            <div className="grid-2">
              <Field label="Name" error={errors.animal_name}>
                <input value={form.animal_name} onChange={set("animal_name")} maxLength={100} autoFocus />
              </Field>
              <Field label="Animal">
                <Select value={type} onChange={setType} options={ANIMAL_TYPES} />
              </Field>
            </div>
            <div className="grid-2">
              <Field label="Breed" error={errors.breed}>
                <input value={form.breed} onChange={set("breed")} maxLength={100} />
              </Field>
              <Field label="Gender">
                <Select value={gender} onChange={setGender} options={GENDERS} />
              </Field>
            </div>
            <div className="grid-2">
              <Field label="Date of birth" error={errors.date_of_birth} hint="If known">
                <input type="date" value={form.date_of_birth} max={todayIso()} onChange={set("date_of_birth")} />
              </Field>
              <Field label="Estimated age" error={errors.estimated_age} hint="If the birth date is unknown, e.g. '2 years'">
                <input value={form.estimated_age} onChange={set("estimated_age")} maxLength={50} />
              </Field>
            </div>
            <Field label="Colour" error={errors.colour}>
              <input value={form.colour} onChange={set("colour")} maxLength={100} />
            </Field>
            <Field label="Identifying marks" error={errors.identifying_marks}>
              <input value={form.identifying_marks} onChange={set("identifying_marks")} maxLength={500} />
            </Field>
            <Field label="Notes" error={errors.general_notes} hint="Allergies, temperament, diet…">
              <textarea rows={3} value={form.general_notes} onChange={set("general_notes")} maxLength={2000} />
            </Field>
          </div>
        </Card>
        <div className="stack">
          <Card title="Profile photo">
            {currentPhoto && !photo.length && <img className="profile-photo mb" src={currentPhoto} alt="" />}
            <FilePicker files={photo} onChange={setPhoto} purpose="ANIMAL_PHOTO" max={1} label={currentPhoto ? "Replace photo" : "Add photo"} />
          </Card>
          <ErrorBox error={error} />
          <div className="row gap">
            <button className="btn btn-primary btn-lg" disabled={!!busy}>{busy ?? (editId ? "Save changes" : "Add animal")}</button>
            <button type="button" className="btn btn-ghost" onClick={() => navigate(-1)}>Cancel</button>
          </div>
        </div>
      </form>
    </>
  );
}
