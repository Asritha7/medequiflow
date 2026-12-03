import type { ButtonHTMLAttributes, ComponentProps, ReactNode } from "react";

export function Button({ children, ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button type="button" {...props} className={`button ${props.className ?? ""}`}>{children}</button>;
}

export function Card({ children }: { children: ReactNode }) {
  return <section className="card rounded-xl border border-border bg-card text-card-foreground">{children}</section>;
}

const symbols = { neutral: "◇", success: "✓", warning: "△", danger: "!", unavailable: "—" };

export function Badge({ tone = "neutral", children }: { tone?: keyof typeof symbols; children: ReactNode }) {
  return <span className="badge" data-tone={tone}><span aria-hidden="true">{symbols[tone]}</span>{children}</span>;
}

export function SelectField({ label, ...props }: ComponentProps<"select"> & { label: string }) {
  return <label className="select-field">{label}<select {...props} /></label>;
}

export function Alert({ children }: { children: ReactNode }) {
  return <div role="alert" className="alert" data-tone="danger">{children}</div>;
}

export function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return <Alert><p>{message}</p><Button onClick={onRetry}>Retry</Button></Alert>;
}

export function Skeleton({ label }: { label: string }) {
  return <span role="status" className="skeleton"><span aria-hidden="true" />{label}</span>;
}

export function EmptyState({ children }: { children: ReactNode }) {
  return <div className="empty-state"><span className="empty-mark" aria-hidden="true">◇</span><div>
    <h2>Screen in development</h2><p>{children}</p>
  </div></div>;
}

const statusLabels = {
  loading: ["neutral", "Loading"], empty: ["neutral", "Empty"], error: ["danger", "Request failed"],
  unavailable: ["unavailable", "Unavailable"], rejected: ["danger", "Rejected"],
  insufficient_evidence: ["warning", "Insufficient evidence"]
} as const;

export function SharedStatus({ kind, detail }: { kind: keyof typeof statusLabels; detail: string }) {
  const [tone, label] = statusLabels[kind];
  return <span role={kind === "error" ? "alert" : "status"}><Badge tone={tone}>{label}</Badge> {detail}</span>;
}
