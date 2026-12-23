// Small shared building blocks used by every page.
import { cloneElement, isValidElement, useEffect, useId, useState, type ReactElement, type ReactNode } from "react";
import { label, statusTone } from "../utils/format";
import type { ReportImage } from "../api/types";

export function Badge({ value, text }: { value: string; text?: string }) {
  return <span className={`badge badge-${statusTone(value)}`}>{text ?? label(value)}</span>;
}

export function Spinner({ text = "Loading…" }: { text?: string }) {
  return (
    <div className="loading" role="status">
      <span className="spinner" aria-hidden /> {text}
    </div>
  );
}

export function ErrorBox({ error, onRetry }: { error: string | null; onRetry?: () => void }) {
  if (!error) return null;
  return (
    <div className="alert alert-error" role="alert">
      <span>{error}</span>
      {onRetry && (
        <button className="btn btn-sm btn-ghost" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <div className="empty-icon" aria-hidden>🐾</div>
      <p className="empty-title">{title}</p>
      {children && <div className="empty-body">{children}</div>}
    </div>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </div>
  );
}

export function Card({ title, actions, children, className = "" }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <div className="card-head">
          {title && <h2>{title}</h2>}
          {actions && <div className="card-actions">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

export function Pagination({ page, pageSize, total, onPage }: { page: number; pageSize: number; total: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (total <= pageSize) return null;
  return (
    <div className="pagination">
      <button className="btn btn-sm btn-ghost" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        ← Previous
      </button>
      <span className="muted">
        Page {page} of {pages} · {total} total
      </span>
      <button className="btn btn-sm btn-ghost" disabled={page >= pages} onClick={() => onPage(page + 1)}>
        Next →
      </button>
    </div>
  );
}

export function Modal({ title, onClose, children, footer, wide }: { title: string; onClose: () => void; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${wide ? "modal-wide" : ""}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head">
          <h2>{title}</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Close">
            ✕
          </button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  );
}

/** A confirmation dialog with an optional text input (reason / note). */
export function PromptDialog({
  title, message, inputLabel, required, confirmText = "Confirm", danger, onConfirm, onClose,
}: {
  title: string;
  message?: ReactNode;
  inputLabel?: string;
  required?: boolean;
  confirmText?: string;
  danger?: boolean;
  onConfirm: (text: string) => Promise<void> | void;
  onClose: () => void;
}) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async () => {
    if (required && !text.trim()) {
      setError(`${inputLabel ?? "This field"} is required`);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onConfirm(text.trim());
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal
      title={title}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose} disabled={busy}>
            Cancel
          </button>
          <button className={`btn ${danger ? "btn-danger" : "btn-primary"}`} onClick={submit} disabled={busy}>
            {busy ? "Please wait…" : confirmText}
          </button>
        </>
      }
    >
      {message && <div className="mb">{message}</div>}
      {inputLabel && (
        <Field label={inputLabel + (required ? "" : " (optional)")}>
          <textarea rows={3} value={text} onChange={(e) => setText(e.target.value)} autoFocus maxLength={1000} />
        </Field>
      )}
      <ErrorBox error={error} />
    </Modal>
  );
}

/** A labelled form control. The label names the control; hint and error are linked with aria-describedby. */
export function Field({ label: text, hint, error, children }: { label: string; hint?: ReactNode; error?: string; children: ReactNode }) {
  const id = useId();
  const noteId = `${id}-note`;
  const note = error ? <span id={noteId} className="field-msg" role="alert">{error}</span> : hint ? <span id={noteId} className="field-hint">{hint}</span> : null;
  // Form controls get an id (for the label) and aria-describedby; other content (chips, pickers) is wrapped in a group.
  if (isValidElement(children) && (children.type === Select || (typeof children.type === "string" && ["input", "select", "textarea"].includes(children.type)))) {
    const control = cloneElement(children as ReactElement<Record<string, unknown>>, {
      id,
      "aria-describedby": note ? noteId : undefined,
      "aria-invalid": error ? true : undefined,
    });
    return (
      <div className={`field ${error ? "field-error" : ""}`}>
        <label className="field-label" htmlFor={id}>{text}</label>
        {control}
        {note}
      </div>
    );
  }
  return (
    <div className={`field ${error ? "field-error" : ""}`} role="group" aria-labelledby={`${id}-label`}>
      <span className="field-label" id={`${id}-label`}>{text}</span>
      {children}
      {note}
    </div>
  );
}

export function Select<T extends string>({ value, onChange, options, placeholder, format = label, ...rest }: {
  value: T | "";
  onChange: (v: T | "") => void;
  options: readonly T[];
  placeholder?: string;
  format?: (v: T) => string;
  id?: string;
  "aria-describedby"?: string;
  "aria-invalid"?: boolean;
  "aria-label"?: string;
}) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value as T | "")} aria-label={rest.id ? undefined : placeholder} {...rest}>
      {placeholder !== undefined && <option value="">{placeholder}</option>}
      {options.map((o) => (
        <option key={o} value={o}>
          {format(o)}
        </option>
      ))}
    </select>
  );
}

export function StatCard({ value, text, tone = "brand", hint }: { value: number | string; text: string; tone?: string; hint?: string }) {
  return (
    <div className={`stat stat-${tone}`}>
      <div className="stat-value">{value}</div>
      <div className="stat-label">{text}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </div>
  );
}

export function Gallery({ images, empty = "No photos" }: { images: { url: string; upload_id: number }[] | ReportImage[]; empty?: string }) {
  const [open, setOpen] = useState<string | null>(null);
  if (!images.length) return <p className="muted">{empty}</p>;
  return (
    <>
      <div className="gallery">
        {images.map((img) => (
          <button key={img.upload_id} className="thumb" onClick={() => setOpen(img.url)} aria-label="Open photo">
            <img src={img.url} alt="" loading="lazy" />
          </button>
        ))}
      </div>
      {open && (
        <div className="lightbox" onClick={() => setOpen(null)}>
          <img src={open} alt="" />
        </div>
      )}
    </>
  );
}

export function KeyValue({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="kv">
      {items.map(([k, v]) => (
        <div key={k}>
          <dt>{k}</dt>
          <dd>{v ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Tabs<T extends string>({ tabs, active, onChange }: { tabs: { id: T; text: string; count?: number }[]; active: T; onChange: (t: T) => void }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((t) => (
        <button key={t.id} role="tab" aria-selected={active === t.id} className={`tab ${active === t.id ? "active" : ""}`} onClick={() => onChange(t.id)}>
          {t.text}
          {t.count !== undefined && <span className="tab-count">{t.count}</span>}
        </button>
      ))}
    </div>
  );
}
