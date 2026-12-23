// The 3-step upload flow: presign -> PUT the bytes to storage -> confirm.
// The PUT goes straight to storage (S3 in production) with the headers the backend returned;
// it carries no Authorization header and no AWS credentials ever reach the browser.
import { ApiError } from "./client";
import { uploadsApi } from "./endpoints";
import type { DocumentType, UploadPurpose } from "./types";

export const IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];
export const DOCUMENT_TYPES_MIME = [...IMAGE_TYPES, "application/pdf"];
export const MAX_IMAGE_MB = 10;
export const MAX_DOCUMENT_MB = 15;

export function checkFile(file: File, purpose: UploadPurpose): string | null {
  const isDoc = purpose === "ANIMAL_DOCUMENT";
  const allowed = isDoc ? DOCUMENT_TYPES_MIME : IMAGE_TYPES;
  if (!allowed.includes(file.type)) {
    return `${file.name}: only ${isDoc ? "JPEG, PNG, WebP or PDF" : "JPEG, PNG or WebP"} files are allowed`;
  }
  const maxMb = isDoc ? MAX_DOCUMENT_MB : MAX_IMAGE_MB;
  if (file.size > maxMb * 1024 * 1024) return `${file.name}: larger than ${maxMb} MB`;
  if (file.size === 0) return `${file.name}: the file is empty`;
  return null;
}

/** Uploads one file and returns its upload_id, ready to attach to a report or record. */
export async function uploadFile(file: File, purpose: UploadPurpose, documentType?: DocumentType | null): Promise<number> {
  const problem = checkFile(file, purpose);
  if (problem) throw new ApiError(400, "invalid_file", problem);

  const p = await uploadsApi.presign({
    purpose,
    filename: file.name,
    content_type: file.type,
    file_size: file.size,
    document_type: documentType ?? null,
  });
  const put = await fetch(p.upload_url, { method: p.method || "PUT", headers: p.headers, body: file });
  if (!put.ok) throw new ApiError(put.status, "upload_failed", `Uploading ${file.name} failed (HTTP ${put.status})`);
  await uploadsApi.confirm(p.upload_id);
  return p.upload_id;
}

export async function uploadFiles(files: File[], purpose: UploadPurpose, documentType?: DocumentType | null): Promise<number[]> {
  const ids: number[] = [];
  for (const f of files) ids.push(await uploadFile(f, purpose, documentType));
  return ids;
}
