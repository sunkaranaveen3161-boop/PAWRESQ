import type { ReactNode } from "react";

export function AuthShell({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <div className="auth">
      <div className="auth-hero">
        <div className="brand brand-light">
          <img src="/favicon.svg" alt="" width={40} height={40} />
          <div className="brand-name">PAWRESQ</div>
        </div>
        <h2>Help animals in trouble, faster.</h2>
        <ul className="hero-points">
          <li><span aria-hidden>🚨</span> Report an injured or trapped animal with photos and your location</li>
          <li><span aria-hidden>🚑</span> Nearby volunteer rescuers are alerted, and the first to accept takes the case</li>
          <li><span aria-hidden>🔎</span> Lost & Found with photo matching for dogs and cats</li>
          <li><span aria-hidden>💉</span> Keep your pet's health records and reminders in one place</li>
        </ul>
      </div>
      <div className="auth-panel">
        <div className="auth-card">
          <h1>{title}</h1>
          {subtitle && <p className="muted mb">{subtitle}</p>}
          {children}
        </div>
      </div>
    </div>
  );
}

export const PASSWORD_HINT = "8–64 characters, with at least one letter and one number";

export function passwordProblem(p: string): string | null {
  if (p.length < 8 || p.length > 64) return "Use 8–64 characters";
  if (!/[A-Za-z]/.test(p) || !/[0-9]/.test(p)) return "Include at least one letter and one number";
  return null;
}

export function phoneProblem(p: string, required = false): string | null {
  const v = p.replace(/[\s-]/g, "");
  if (!v) return required ? "Phone number is required" : null;
  return /^\+?[0-9]{7,15}$/.test(v) ? null : "Enter a valid phone number (7–15 digits, optional +)";
}
