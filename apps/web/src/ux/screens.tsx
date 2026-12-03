import { designPrinciples, informationHierarchy, responsiveViewports } from "./design-tokens";
import { opportunities, reviewItem } from "./fixtures";
import {
  ApprovalBanner,
  Button,
  ConfidenceIndicator,
  CostBadge,
  Dialog,
  DiffViewShell,
  Drawer,
  EmptyState,
  ErrorState,
  EvidenceChip,
  FilterBar,
  ScoreBreakdown,
  Skeleton,
  Tabs,
  TextInput,
  Tooltip,
} from "./primitives";
import { ConsoleScreen } from "./shell";

export function PublicOverviewScreen() {
  return (
    <main className="public-page">
      <section className="public-hero">
        <p>EarnPilot</p>
        <h1>Evidence-led opportunity operations for solo builders.</h1>
        <span>
          A portfolio prototype for validating paid developer opportunities without pretending
          estimates are outcomes.
        </span>
        <div className="hero-actions">
          <Button tone="accent" href="/demo">
            View redacted demo
          </Button>
          <Button href="/sign-in">Administrator sign in</Button>
        </div>
      </section>
      <section className="principles-band" aria-label="Design principles">
        {designPrinciples.map((principle) => (
          <article key={principle}>
            <strong>{principle}</strong>
            <span>Operational language, explicit confidence, and preserved unknowns.</span>
          </article>
        ))}
      </section>
      <section className="case-study-grid" aria-label="Product case study">
        <article>
          <p>Architecture</p>
          <h2>Typed boundaries, one database owner</h2>
          <span>
            Next.js calls FastAPI through a generated OpenAPI client. SQLAlchemy and Alembic remain
            the only schema owners.
          </span>
        </article>
        <article>
          <p>Safety</p>
          <h2>Evidence, isolation, approval</h2>
          <span>
            Immutable source evidence, bounded execution and exact-hash approvals separate
            recommendations from external action.
          </span>
        </article>
        <article>
          <p>Measured status</p>
          <h2>Engineering evidence, not income claims</h2>
          <span>
            Automated regression, accessibility and build checks are recorded. Real production
            earnings and end-to-end deployment remain unproven until supported by evidence.
          </span>
        </article>
      </section>
      <section className="public-boundary" aria-label="Product boundary">
        <strong>No income guarantee. No fabricated earnings.</strong>
        <span>
          The portfolio demo uses labelled, redacted fixtures. Unknown and unmeasured outcomes stay
          unknown.
        </span>
      </section>
    </main>
  );
}

export function PortfolioDemoScreen() {
  return (
    <div className="demo-page">
      <a className="skip-link" href="#demo-content">
        Skip to demo
      </a>
      <header className="demo-header">
        <a className="brand-mark" href="/" aria-label="Return to EarnPilot overview">
          EP
        </a>
        <div>
          <p>Portfolio demonstration</p>
          <h1>Redacted operator briefing</h1>
        </div>
        <EvidenceChip>Fixture data — not real earnings</EvidenceChip>
      </header>
      <main id="demo-content">
        <section className="demo-boundary" aria-label="Demo data boundary">
          <strong>This mode contains no private opportunity or financial records.</strong>
          <span>
            Values below demonstrate state communication only. Payout, acceptance and earned income
            remain unknown.
          </span>
        </section>
        <section className="metric-grid" aria-label="Redacted fixture summary">
          {[
            ["Reviewed fixtures", "12", "Synthetic records for interface demonstration"],
            ["Realistic candidates", "Unknown", "No live source is connected in demo mode"],
            ["Confirmed revenue", "Unknown", "No fabricated earnings"],
            ["Decision", "PAUSE", "Collect real outcomes before learning"],
          ].map(([label, value, note]) => (
            <article className="metric" key={label}>
              <span>{label}</span>
              <strong>{value}</strong>
              <small>{note}</small>
            </article>
          ))}
        </section>
        <section className="demo-flow" aria-label="Approval-gated workflow">
          {[
            ["01", "Discover", "Read public evidence through official sources."],
            ["02", "Evaluate", "Preserve uncertainty and explain every score."],
            ["03", "Prepare", "Isolate untrusted code and hash review artifacts."],
            ["04", "Approve", "Bind human approval to one exact artifact."],
            ["05", "Measure", "Compare recorded outcomes without self-modification."],
          ].map(([number, title, copy]) => (
            <article key={number}>
              <span>{number}</span>
              <h2>{title}</h2>
              <p>{copy}</p>
            </article>
          ))}
        </section>
        <section className="public-boundary">
          <strong>Current production boundary</strong>
          <span>
            R2, Fly Machine lifecycle and production end-to-end evidence remain deferred. This demo
            does not imply production readiness.
          </span>
        </section>
      </main>
    </div>
  );
}

export function SignInScreen() {
  return (
    <main className="sign-in-page">
      <section className="sign-in-panel">
        <p>Operator access</p>
        <h1>Sign in to the fixture console</h1>
        <TextInput label="Email address" placeholder="operator@example.com" type="email" />
        <TextInput label="Password" placeholder="Fixture only" type="password" />
        <Button tone="accent" href="/overview">
          Continue to console
        </Button>
        <small>No authentication backend is connected in Phase 4.</small>
      </section>
    </main>
  );
}

export function OverviewScreen() {
  return (
    <ConsoleScreen active="Overview" eyebrow="Operator overview" title="Evidence posture">
      <section className="metric-grid">
        {[
          ["Reviewed fixtures", "30", "Phase 1 sample baseline"],
          ["Attemptable now", "3", "Estimated, not confirmed income"],
          ["Pending approval", "1", "No write action queued"],
          ["Unknown rewards", "7", "Preserved until verified"],
        ].map(([label, value, note]) => (
          <article className="metric" key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
            <small>{note}</small>
          </article>
        ))}
      </section>
      <section className="panel">
        <header className="section-header">
          <h2>Information hierarchy</h2>
          <Tooltip label="Scores are explanations, not automation." />
        </header>
        <ol className="hierarchy-list">
          {informationHierarchy.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ol>
      </section>
    </ConsoleScreen>
  );
}

export function OpportunitiesScreen() {
  return (
    <ConsoleScreen active="Opportunities" eyebrow="Fixture feed" title="Opportunities under review">
      <FilterBar />
      <section className="table-panel" aria-label="Opportunity feed">
        <table>
          <thead>
            <tr>
              <th>Opportunity</th>
              <th>Status</th>
              <th>Evidence</th>
              <th>Confidence</th>
              <th>Cost</th>
            </tr>
          </thead>
          <tbody>
            {opportunities.map((item) => (
              <tr key={item.id}>
                <td>
                  <a href={`/opportunities/${item.id}`}>{item.title}</a>
                  <small>{item.organization}</small>
                </td>
                <td>{item.state}</td>
                <td>
                  <EvidenceChip stale={item.stale}>{item.evidence}</EvidenceChip>
                </td>
                <td>
                  <ConfidenceIndicator value={item.confidence} />
                </td>
                <td>
                  <CostBadge>{item.cost}</CostBadge>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <EmptyState />
    </ConsoleScreen>
  );
}

export function OpportunityDetailScreen() {
  return (
    <ConsoleScreen
      active="Opportunities"
      eyebrow={reviewItem.organization}
      title={reviewItem.title}
    >
      <section className="detail-grid">
        <article className="panel">
          <h2>Decision record</h2>
          <dl className="definition-list">
            <div>
              <dt>Reward</dt>
              <dd>{reviewItem.reward}</dd>
            </div>
            <div>
              <dt>Deadline</dt>
              <dd>{reviewItem.deadline}</dd>
            </div>
            <div>
              <dt>Estimate</dt>
              <dd>{reviewItem.estimate}</dd>
            </div>
            <div>
              <dt>Stack</dt>
              <dd>{reviewItem.stack.join(", ")}</dd>
            </div>
          </dl>
        </article>
        <article className="panel">
          <h2>Why this score exists</h2>
          <ScoreBreakdown score={reviewItem.score} />
        </article>
      </section>
      <Drawer>
        <h2>Evidence drawer</h2>
        <EvidenceChip>{reviewItem.evidence}</EvidenceChip>
        <p>Evidence is current for the fixture. Reverify before any real attempt.</p>
      </Drawer>
    </ConsoleScreen>
  );
}

export function ApprovalScreen() {
  return (
    <ConsoleScreen active="Approval" eyebrow="Review gate" title="Approval review">
      <ApprovalBanner />
      <Dialog>
        <p>
          Prepared action: start a local attempt branch. External comments, claims, submissions, and
          GitHub writes remain disabled.
        </p>
        <div className="button-row">
          <Button>Reject</Button>
          <Button tone="accent">Approve fixture action</Button>
        </div>
      </Dialog>
      <DiffViewShell />
    </ConsoleScreen>
  );
}

export function AnalyticsScreen() {
  return (
    <ConsoleScreen active="Analytics" eyebrow="Outcome analytics" title="Validation signals">
      <Tabs items={["Supply", "Effort", "Evidence"]} active="Supply" />
      <section className="analytics-grid">
        <article className="panel">
          <h2>Stack distribution</h2>
          <div className="bar-list">
            {["TypeScript", "Python", "PostgreSQL", "OpenAPI"].map((label, index) => (
              <div className="bar-row" key={label}>
                <span>{label}</span>
                <meter max={100} value={80 - index * 14}>
                  {80 - index * 14}%
                </meter>
              </div>
            ))}
          </div>
        </article>
        <article className="panel">
          <h2>Responsive checkpoints</h2>
          <ul className="compact-list">
            {responsiveViewports.map((item) => (
              <li key={item.name}>
                {item.name}: {item.width}px
              </li>
            ))}
          </ul>
        </article>
      </section>
      <ErrorState />
    </ConsoleScreen>
  );
}

export function SettingsScreen() {
  return (
    <ConsoleScreen active="Settings" eyebrow="Operator settings" title="Configuration boundaries">
      <section className="settings-grid">
        <article className="panel">
          <h2>Theme</h2>
          <label className="switch-row" htmlFor="theme-light">
            <input id="theme-light" name="theme" type="radio" defaultChecked />
            <span>Use system preference</span>
          </label>
          <label className="switch-row" htmlFor="theme-dark">
            <input id="theme-dark" name="theme" type="radio" />
            <span>Preview dark operations theme</span>
          </label>
        </article>
        <article className="panel">
          <h2>Data policy</h2>
          <Skeleton />
          <p>
            Production artifacts require R2 after the deferred gate. Local filesystem remains
            development-only.
          </p>
        </article>
      </section>
    </ConsoleScreen>
  );
}
