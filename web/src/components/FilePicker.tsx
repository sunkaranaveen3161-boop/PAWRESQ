// Choose files with previews; the parent uploads them on submit.
import { useEffect, useMemo, useRef, useState } from "react";
import { checkFile } from "../api/upload";
import type { UploadPurpose } from "../api/types";
import { formatBytes } from "../utils/format";

export function FilePicker({
  files, onChange, purpose, max = 5, label = "Add photos",
}: {
  files: File[];
  onChange: (files: File[]) => void;
  purpose: UploadPurpose;
  max?: number;
  label?: string;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const isDoc = purpose === "ANIMAL_DOCUMENT";
  const previews = useMemo(() => files.map((f) => (f.type.startsWith("image/") ? URL.createObjectURL(f) : null)), [files]);
  useEffect(() => () => previews.forEach((u) => u && URL.revokeObjectURL(u)), [previews]);

  const add = (list: FileList | null) => {
    if (!list) return;
    const next = [...files];
    for (const f of Array.from(list)) {
      const problem = checkFile(f, purpose);
      if (problem) {
        setError(problem);
        continue;
      }
      if (next.length >= max) {
        setError(`At most ${max} file${max > 1 ? "s" : ""}`);
        break;
      }
      next.push(f);
    }
    onChange(next);
    if (input.current) input.current.value = "";
  };

  return (
    <div className="file-picker">
      <div className="file-list">
        {files.map((f, i) => (
          <div key={i} className="file-item">
            {previews[i] ? <img src={previews[i]!} alt="" /> : <div className="file-icon">PDF</div>}
            <div className="file-meta">
              <span className="file-name" title={f.name}>{f.name}</span>
              <span className="muted small">{formatBytes(f.size)}</span>
            </div>
            <button type="button" className="icon-btn" aria-label={`Remove ${f.name}`} onClick={() => onChange(files.filter((_, j) => j !== i))}>
              ✕
            </button>
          </div>
        ))}
        {files.length < max && (
          <button type="button" className="file-add" onClick={() => { setError(null); input.current?.click(); }}>
            <span aria-hidden>＋</span>
            {label}
            <span className="muted small">{isDoc ? "JPEG, PNG, WebP or PDF · 15 MB" : "JPEG, PNG or WebP · 10 MB"}</span>
          </button>
        )}
      </div>
      <input
        ref={input}
        type="file"
        hidden
        multiple={max > 1}
        accept={isDoc ? "image/jpeg,image/png,image/webp,application/pdf" : "image/jpeg,image/png,image/webp"}
        onChange={(e) => add(e.target.files)}
      />
      {error && <p className="field-msg">{error}</p>}
    </div>
  );
}
