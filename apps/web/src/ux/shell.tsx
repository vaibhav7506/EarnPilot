import type { ReactNode } from "react";
import { activity } from "./fixtures";
import { Button, EvidenceChip, TextInput } from "./primitives";

const navigation = [
  ["Overview", "/overview"],
  ["Opportunities", "/opportunities"],
  ["Sources", "/source-health"],
  ["Costs", "/costs"],
  ["Finance", "/finance"],
  ["Analytics", "/analytics"],
  ["Settings", "/settings"],
] as const;

export function ConsoleScreen({
  active,
  title,
  eyebrow,
  children,
  operator,
  statusItems,
  context = "Real API data. External writes and code execution remain disabled.",
}: {
  active: string;
  title: string;
  eyebrow: string;
  children: ReactNode;
  operator?: { login: string };
  statusItems?: readonly string[];
  context?: string;
}) {
  return (
    <div className="console-shell">
      <a className="skip-link" href="#content">
        Skip to content
      </a>
      <aside className="sidebar" aria-label="Primary navigation">
        <a className="brand-mark" href="/" aria-label="EarnPilot public overview">
          EP
        </a>
        <nav>
          {navigation.map(([label, href]) => (
            <a aria-current={active === label ? "page" : undefined} href={href} key={label}>
              {label}
            </a>
          ))}
        </nav>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <div className="command-area">
            <TextInput
              label="Command search"
              placeholder="Search opportunities, evidence, approvals"
              type="search"
            />
          </div>
          <section className="topbar-actions" aria-label="Notifications and approvals">
            {operator ? (
              <span className="operator-label">@{operator.login}</span>
            ) : (
              <Button>2 alerts</Button>
            )}
            {operator ? (
              <form action="/auth/sign-out" method="post">
                <Button type="submit">Sign out</Button>
              </form>
            ) : (
              <Button tone="accent" href="/approval">
                1 approval pending
              </Button>
            )}
          </section>
        </header>
        <main id="content" className="content-grid">
          <section className="page-column">
            <header className="page-header">
              <p>{eyebrow}</p>
              <h1>{title}</h1>
              <span>{context}</span>
            </header>
            {children}
          </section>
          <aside className="status-rail" aria-label="System status">
            <h2>Status</h2>
            <EvidenceChip>R2 deferred</EvidenceChip>
            <EvidenceChip>Fly deferred</EvidenceChip>
            <EvidenceChip>{operator ? "Authenticated admin" : "Local fixtures"}</EvidenceChip>
            <ol>
              {(statusItems ?? activity).map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ol>
          </aside>
        </main>
      </div>
    </div>
  );
}
