import type { ReactNode } from "react";

type Tone = "neutral" | "accent" | "success" | "warning" | "danger";

export function Button({
  children,
  tone = "neutral",
  href,
  type = "button",
}: {
  children?: ReactNode;
  tone?: Tone;
  href?: string;
  type?: "button" | "submit" | "reset";
}) {
  const className = `button button-${tone}`;
  if (href) {
    return (
      <a className={className} href={href}>
        {children}
      </a>
    );
  }
  return (
    <button className={className} type={type}>
      {children}
    </button>
  );
}

export function TextInput({
  label,
  placeholder,
  type = "text",
}: {
  label: string;
  placeholder: string;
  type?: "text" | "email" | "password" | "search";
}) {
  const id = label.toLowerCase().replaceAll(" ", "-");
  return (
    <label className="field" htmlFor={id}>
      <span>{label}</span>
      <input id={id} type={type} placeholder={placeholder} aria-label={label} />
    </label>
  );
}

export function EvidenceChip({
  children,
  stale = false,
}: {
  children?: ReactNode;
  stale?: boolean;
}) {
  return (
    <span className={stale ? "evidence-chip evidence-stale" : "evidence-chip"}>{children}</span>
  );
}

export function CostBadge({ children }: { children: ReactNode }) {
  return <span className="cost-badge">{children}</span>;
}

export function ConfidenceIndicator({ value }: { value: number }) {
  return (
    <span className="confidence">
      <span className="confidence-track" aria-hidden="true">
        <span className="confidence-fill" style={{ width: `${value}%` }} />
      </span>
      <span>{value}% confidence</span>
    </span>
  );
}

export function ScoreBreakdown({
  score,
}: {
  score: { fit: number; clarity: number; competition: number; payout: number };
}) {
  const rows = [
    ["Skill fit", score.fit, "Matched stack and prior work"],
    ["Task clarity", score.clarity, "Acceptance notes and test path"],
    ["Competition", score.competition, "Existing PRs and assignee state"],
    ["Payout confidence", score.payout, "Reward evidence and platform history"],
  ] as const;
  return (
    <section className="score-breakdown" aria-label="Score breakdown">
      {rows.map(([label, value, note]) => (
        <div className="score-row" key={label}>
          <span>{label}</span>
          <strong>{value}/5</strong>
          <small>{note}</small>
        </div>
      ))}
    </section>
  );
}

export function Tabs({ items, active }: { items: string[]; active: string }) {
  return (
    <div className="tabs" role="tablist" aria-label="Page sections">
      {items.map((item) => (
        <button
          aria-selected={item === active}
          className={item === active ? "tab tab-active" : "tab"}
          key={item}
          role="tab"
          type="button"
        >
          {item}
        </button>
      ))}
    </div>
  );
}

export function FilterBar() {
  return (
    <form className="filter-bar" aria-label="Opportunity filters">
      <TextInput
        label="Search evidence"
        placeholder="Repository, organization, stack"
        type="search"
      />
      <label className="field compact-field" htmlFor="state-filter">
        <span>Status</span>
        <select id="state-filter" aria-label="Status">
          <option>Open</option>
          <option>Pending evidence</option>
          <option>Claimed</option>
          <option>Stale</option>
        </select>
      </label>
      <Button>Apply filters</Button>
    </form>
  );
}

export function EmptyState() {
  return (
    <section className="empty-state" aria-label="Empty state">
      <p>No verified candidates in this view.</p>
      <small>Broaden filters or refresh public evidence before changing assumptions.</small>
    </section>
  );
}

export function Skeleton() {
  return (
    <div className="skeleton-stack" role="status" aria-label="Loading placeholder" aria-busy="true">
      <span />
      <span />
      <span />
    </div>
  );
}

export function ErrorState() {
  return (
    <section className="error-state" role="alert">
      <strong>Evidence refresh failed</strong>
      <span>Keep current values marked unknown until public verification succeeds.</span>
    </section>
  );
}

export function Drawer({ children }: { children: ReactNode }) {
  return (
    <aside className="drawer" aria-label="Evidence drawer">
      {children}
    </aside>
  );
}

export function Dialog({ children }: { children: ReactNode }) {
  return (
    <section
      className="dialog-shell"
      role="dialog"
      aria-labelledby="dialog-title"
      aria-modal="false"
    >
      <h2 id="dialog-title">Approval checkpoint</h2>
      {children}
    </section>
  );
}

export function Tooltip({ label }: { label: string }) {
  return (
    <span className="tooltip-host">
      <button aria-describedby="tip-evidence" className="icon-button" type="button">
        i
      </button>
      <span id="tip-evidence" role="tooltip">
        {label}
      </span>
    </span>
  );
}

export function ApprovalBanner() {
  return (
    <section className="approval-banner" aria-label="Immutable approval rule">
      <strong>Approval required before any external action.</strong>
      <span>This prototype cannot claim, comment, submit, or write to GitHub.</span>
    </section>
  );
}

export function DiffViewShell() {
  return (
    <section className="diff-shell" aria-label="Diff preview">
      <header>
        <span>Proposed change preview</span>
        <EvidenceChip>Read-only fixture</EvidenceChip>
      </header>
      <pre>
        <code>{`- status: unknown\n+ status: pending verification\n+ evidence: public issue comment, 11h ago`}</code>
      </pre>
    </section>
  );
}
