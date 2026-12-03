import type {
  CostMonitor,
  DashboardOpportunityDetail,
  DashboardOpportunityPage,
  DashboardOverview,
  DashboardSettings,
  SourceStatusResponse,
} from "@earnpilot/openapi-client";
import type { AdminSession } from "../lib/auth";
import { updateSettings, updateTriage } from "../lib/actions";
import { CostBadge, EmptyState, EvidenceChip } from "./primitives";
import { ConsoleScreen } from "./shell";

const money = (value: number | string | null, currency = "USD") =>
  value === null ? "Unknown" : `${currency} ${Number(value).toFixed(2)}`;
const date = (value: string | null) =>
  value
    ? new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(
        new Date(value),
      )
    : "Unknown";
const status = (sourceStatus: string) => [
  `GitHub source: ${sourceStatus}`,
  "R2 validation deferred",
  "Fly validation deferred",
];

export function RealOverviewScreen({
  data,
  admin,
}: {
  data: DashboardOverview;
  admin: AdminSession;
}) {
  const metrics = [
    ["Real opportunities", data.total_opportunities, "Canonical records from the discovery API"],
    ["Eligible", data.eligible, "Deterministic gate passed; unknowns preserved"],
    ["Scored", data.scored, "Schema-validated estimates, not outcomes"],
    ["Needs freshness review", data.stale_or_unknown, "Stale and unknown evidence stays visible"],
  ] as const;
  return (
    <ConsoleScreen
      active="Overview"
      eyebrow="Authenticated overview"
      title="Evidence posture"
      operator={admin}
      statusItems={status(data.source_status)}
    >
      <section className="metric-grid">
        {metrics.map(([label, value, note]) => (
          <article className="metric" key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
            <small>{note}</small>
          </article>
        ))}
      </section>
      <section className="detail-grid">
        <article className="panel">
          <h2>Triage position</h2>
          <dl className="definition-list">
            <div>
              <dt>Shortlisted</dt>
              <dd>{data.shortlisted}</dd>
            </div>
            <div>
              <dt>Rejected</dt>
              <dd>{data.rejected}</dd>
            </div>
            <div>
              <dt>Source success</dt>
              <dd>{date(data.source_last_success_at)}</dd>
            </div>
          </dl>
        </article>
        <article className="panel">
          <h2>Model cost</h2>
          <dl className="definition-list">
            <div>
              <dt>Today</dt>
              <dd>{money(data.cost_today_usd)}</dd>
            </div>
            <div>
              <dt>This month</dt>
              <dd>{money(data.cost_month_usd)}</dd>
            </div>
          </dl>
          <p>
            Model costs are operational spend. Estimated opportunity value is not earned income.
          </p>
        </article>
      </section>
    </ConsoleScreen>
  );
}

export type FeedQuery = {
  q?: string | undefined;
  state?: string | undefined;
  triage?: string | undefined;
  freshness?: string | undefined;
  sort?: string | undefined;
  order?: string | undefined;
  cursor?: string | undefined;
};

export function RealOpportunitiesScreen({
  data,
  admin,
  query,
}: {
  data: DashboardOpportunityPage;
  admin: AdminSession;
  query: FeedQuery;
}) {
  return (
    <ConsoleScreen
      active="Opportunities"
      eyebrow="Real opportunity feed"
      title="Evidence-ranked review queue"
      operator={admin}
      statusItems={[
        `${data.total} matching records`,
        "Unknown fields remain explicit",
        "No external actions enabled",
      ]}
    >
      <form className="filter-bar" method="get" aria-label="Opportunity filters">
        <label className="field">
          <span>Search</span>
          <input
            name="q"
            type="search"
            defaultValue={query.q}
            placeholder="Repository, organization, title"
          />
        </label>
        <label className="field compact-field">
          <span>State</span>
          <select name="state" defaultValue={query.state ?? ""}>
            <option value="">All states</option>
            {["NORMALIZED", "ELIGIBLE", "SCORING", "SCORED", "STALE", "INELIGIBLE"].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        <label className="field compact-field">
          <span>Triage</span>
          <select name="triage" defaultValue={query.triage ?? ""}>
            <option value="">All triage</option>
            {["NONE", "SHORTLISTED", "REJECTED"].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        <label className="field compact-field">
          <span>Freshness</span>
          <select name="freshness" defaultValue={query.freshness ?? ""}>
            <option value="">Any freshness</option>
            {["current", "stale", "unknown"].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        <label className="field compact-field">
          <span>Sort</span>
          <select name="sort" defaultValue={query.sort ?? "updated"}>
            <option value="updated">Recently updated</option>
            <option value="score">Score</option>
            <option value="cost">Model cost</option>
            <option value="effort">Estimated effort</option>
          </select>
        </label>
        <label className="field compact-field">
          <span>Order</span>
          <select name="order" defaultValue={query.order ?? "desc"}>
            <option value="desc">Descending</option>
            <option value="asc">Ascending</option>
          </select>
        </label>
        <button className="button button-accent" type="submit">
          Apply
        </button>
      </form>
      {data.items.length ? (
        <section className="table-panel" aria-label="Opportunity feed">
          <table>
            <thead>
              <tr>
                <th>Opportunity</th>
                <th>State</th>
                <th>Freshness</th>
                <th>Score</th>
                <th>Estimated effort</th>
                <th>Model cost</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((item) => (
                <tr key={item.id}>
                  <td>
                    <a href={`/opportunities/${item.id}`}>{item.title}</a>
                    <small>
                      {item.organization ?? "Unknown organization"} ·{" "}
                      {item.repository ?? "Unknown repository"}
                    </small>
                  </td>
                  <td>{item.triage_status !== "NONE" ? item.triage_status : item.state}</td>
                  <td>
                    <EvidenceChip stale={item.freshness !== "current"}>
                      {item.freshness}
                    </EvidenceChip>
                  </td>
                  <td>{item.total_score === null ? "Unknown" : `${item.total_score}/100`}</td>
                  <td>
                    {item.estimated_hours_likely === null
                      ? "Unknown"
                      : `${item.estimated_hours_likely}h likely`}
                  </td>
                  <td>
                    <CostBadge>{money(item.llm_cost_usd)}</CostBadge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ) : (
        <EmptyState />
      )}
      {data.next_cursor ? (
        <a
          className="button"
          href={`?${new URLSearchParams({ ...query, cursor: data.next_cursor } as Record<string, string>)}`}
        >
          Next page
        </a>
      ) : null}
    </ConsoleScreen>
  );
}

function dimensionEntries(score: Record<string, unknown> | null) {
  if (!score) return [];
  return Object.entries(score)
    .filter(([, value]) => typeof value === "object" && value !== null && "score" in value)
    .map(
      ([key, value]) =>
        [key, value as { score: number; rationale: string; uncertainty: number | string }] as const,
    );
}

export function RealOpportunityDetailScreen({
  data,
  admin,
}: {
  data: DashboardOpportunityDetail;
  admin: AdminSession;
}) {
  const item = data.opportunity;
  const normalized = data.normalized_data;
  return (
    <ConsoleScreen
      active="Opportunities"
      eyebrow={item.organization ?? "Unknown organization"}
      title={item.title}
      operator={admin}
      statusItems={[
        `Evidence: ${item.freshness}`,
        `Eligibility: ${item.eligibility_reason ?? "unknown"}`,
        `Triage: ${item.triage_status}`,
      ]}
    >
      <section className="triage-bar" aria-label="Internal triage controls">
        <strong>Internal triage</strong>
        <form action={updateTriage}>
          <input type="hidden" name="opportunity_id" value={item.id} />
          <input type="hidden" name="expected_version" value={item.triage_version} />
          <input type="hidden" name="status" value="SHORTLISTED" />
          <button className="button button-accent" type="submit">
            Shortlist
          </button>
        </form>
        <form action={updateTriage}>
          <input type="hidden" name="opportunity_id" value={item.id} />
          <input type="hidden" name="expected_version" value={item.triage_version} />
          <input type="hidden" name="status" value="REJECTED" />
          <label className="field">
            <span>Rejection reason</span>
            <input name="reason" required maxLength={2000} />
          </label>
          <button className="button button-danger" type="submit">
            Reject
          </button>
        </form>
        {item.triage_status !== "NONE" ? (
          <form action={updateTriage}>
            <input type="hidden" name="opportunity_id" value={item.id} />
            <input type="hidden" name="expected_version" value={item.triage_version} />
            <input type="hidden" name="status" value="NONE" />
            <button className="button" type="submit">
              Clear triage
            </button>
          </form>
        ) : null}
      </section>
      <section className="detail-grid">
        <article className="panel">
          <h2>Decision facts</h2>
          <dl className="definition-list">
            <div>
              <dt>Canonical state</dt>
              <dd>{item.state}</dd>
            </div>
            <div>
              <dt>Eligibility</dt>
              <dd>
                {item.eligible === null
                  ? "Unknown"
                  : item.eligible
                    ? "Eligible"
                    : `Ineligible · ${item.eligibility_reason}`}
              </dd>
            </div>
            <div>
              <dt>Estimated value</dt>
              <dd>{money(item.estimated_value_amount, item.estimated_value_currency ?? "USD")}</dd>
            </div>
            <div>
              <dt>Estimated effort</dt>
              <dd>
                {item.estimated_hours_likely === null
                  ? "Unknown"
                  : `${item.estimated_hours_likely} likely hours`}
              </dd>
            </div>
            <div>
              <dt>Competition</dt>
              <dd>
                {String(normalized.comments ?? "Unknown")} comments ·{" "}
                {Array.isArray(normalized.assignees)
                  ? `${normalized.assignees.length} assignees`
                  : "assignees unknown"}
              </dd>
            </div>
          </dl>
        </article>
        <article className="panel">
          <h2>Score breakdown</h2>
          {dimensionEntries(data.score).length ? (
            <div className="score-breakdown">
              {dimensionEntries(data.score).map(([name, value]) => (
                <div className="score-row" key={name}>
                  <span>{name.replaceAll("_", " ")}</span>
                  <strong>{value.score}</strong>
                  <small>
                    {value.rationale} · uncertainty {value.uncertainty}
                  </small>
                </div>
              ))}
            </div>
          ) : (
            <p>No validated score exists. Unknown is not treated as zero.</p>
          )}
        </article>
      </section>
      <section className="panel">
        <header className="section-header">
          <h2>Source evidence</h2>
          <EvidenceChip stale={item.freshness !== "current"}>{item.freshness}</EvidenceChip>
        </header>
        {data.evidence.length ? (
          <ol className="evidence-list">
            {data.evidence.map((e) => (
              <li key={e.id}>
                <a href={e.source_url} target="_blank" rel="noreferrer">
                  Original public source
                </a>
                <span>
                  Captured {date(e.captured_at)} · SHA-256 {e.content_hash.slice(0, 12)}…
                </span>
                <EvidenceChip stale={e.freshness !== "current"}>{e.freshness}</EvidenceChip>
              </li>
            ))}
          </ol>
        ) : (
          <p>No source snapshot is available.</p>
        )}
      </section>
      <section className="detail-grid">
        <article className="panel">
          <h2>Eligibility evidence</h2>
          {data.eligibility_facts.length ? (
            <ul className="compact-list">
              {data.eligibility_facts.map((fact) => (
                <li key={`${fact.reason_code}-${fact.evidence_path}`}>
                  <strong>{fact.reason_code}</strong> · {fact.fact_status}
                  <br />
                  <span>{fact.explanation}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p>Eligibility has not been evaluated.</p>
          )}
        </article>
        <article className="panel">
          <h2>Scoring cost</h2>
          <p>{money(item.llm_cost_usd)} total recorded model cost.</p>
          <p>
            Provider: {data.score_provider ?? "Unknown"} · model: {data.score_model ?? "Unknown"}
          </p>
          {data.score_risk_flags.length ? (
            <ul className="compact-list">
              {data.score_risk_flags.map((flag) => (
                <li key={flag}>{flag}</li>
              ))}
            </ul>
          ) : (
            <p>No risk flags recorded.</p>
          )}
        </article>
      </section>
    </ConsoleScreen>
  );
}

export function SourceHealthScreen({
  data,
  admin,
}: {
  data: SourceStatusResponse;
  admin: AdminSession;
}) {
  return (
    <ConsoleScreen
      active="Sources"
      eyebrow="Read-only source adapter"
      title="GitHub source health"
      operator={admin}
      statusItems={status(data.health.status)}
    >
      <section className="detail-grid">
        <article className="panel">
          <h2>Adapter status</h2>
          <dl className="definition-list">
            <div>
              <dt>Status</dt>
              <dd>{data.health.status}</dd>
            </div>
            <div>
              <dt>Last success</dt>
              <dd>{date(data.health.last_success_at)}</dd>
            </div>
            <div>
              <dt>Last failure</dt>
              <dd>{date(data.health.last_failure_at)}</dd>
            </div>
            <div>
              <dt>Rate limit</dt>
              <dd>{data.health.rate_limit_remaining ?? "Unknown"}</dd>
            </div>
          </dl>
        </article>
        <article className="panel">
          <h2>Last poll</h2>
          {data.last_poll ? (
            <dl className="definition-list">
              <div>
                <dt>Result</dt>
                <dd>{data.last_poll.status}</dd>
              </div>
              <div>
                <dt>Items</dt>
                <dd>{data.last_poll.item_count}</dd>
              </div>
              <div>
                <dt>Snapshots</dt>
                <dd>{data.last_poll.snapshot_count}</dd>
              </div>
              <div>
                <dt>Closed/stale</dt>
                <dd>{data.last_poll.stale_count}</dd>
              </div>
            </dl>
          ) : (
            <p>No poll has completed.</p>
          )}
        </article>
      </section>
    </ConsoleScreen>
  );
}

export function CostMonitorScreen({ data, admin }: { data: CostMonitor; admin: AdminSession }) {
  return (
    <ConsoleScreen
      active="Costs"
      eyebrow="Model expenditure"
      title="Cost monitor"
      operator={admin}
      statusItems={[
        "Every attempt and retry included",
        "Cached usage separated",
        "Amounts are estimated API cost",
      ]}
    >
      <section className="metric-grid">
        <article className="metric">
          <span>Today</span>
          <strong>{money(data.today_usd)}</strong>
          <small>All recorded model requests</small>
        </article>
        <article className="metric">
          <span>This month</span>
          <strong>{money(data.month_usd)}</strong>
          <small>Budget comparison period</small>
        </article>
        {Object.entries(data.by_provider).map(([provider, value]) => (
          <article className="metric" key={provider}>
            <span>{provider}</span>
            <strong>{money(value)}</strong>
            <small>Latest 100 logged attempts</small>
          </article>
        ))}
      </section>
      {data.attempts.length ? (
        <section className="table-panel">
          <table>
            <thead>
              <tr>
                <th>Provider/model</th>
                <th>Status</th>
                <th>Tokens</th>
                <th>Cached</th>
                <th>Duration</th>
                <th>Cost</th>
              </tr>
            </thead>
            <tbody>
              {data.attempts.map((attempt, index) => (
                <tr key={String(attempt.id ?? index)}>
                  <td>
                    {String(attempt.provider)}
                    <small>{String(attempt.model)}</small>
                  </td>
                  <td>{String(attempt.status)}</td>
                  <td>
                    {String(attempt.input_tokens)} in / {String(attempt.output_tokens)} out
                  </td>
                  <td>{String(attempt.cached_input_tokens)}</td>
                  <td>{String(attempt.duration_ms)}ms</td>
                  <td>{money(String(attempt.cost_usd))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ) : (
        <EmptyState />
      )}
    </ConsoleScreen>
  );
}

const joined = (items: string[]) => items.join(", ");
export function RealSettingsScreen({
  data,
  admin,
}: {
  data: DashboardSettings;
  admin: AdminSession;
}) {
  return (
    <ConsoleScreen
      active="Settings"
      eyebrow="Versioned administrator policy"
      title="Scoring boundaries"
      operator={admin}
      statusItems={[
        data.configured ? "Policy configured" : "Configuration incomplete",
        `Version ${data.version}`,
        "Provider keys never returned",
      ]}
    >
      <form action={updateSettings} className="settings-form">
        <input type="hidden" name="expected_version" value={data.version} />
        <section className="settings-grid">
          <fieldset className="panel">
            <legend>Skill and eligibility profile</legend>
            {[
              ["skills", "Skills", joined(data.skills)],
              ["excluded_stacks", "Excluded stacks", joined(data.excluded_stacks)],
              ["available_platforms", "Available platforms", joined(data.available_platforms)],
              [
                "available_payout_methods",
                "Available payout methods",
                joined(data.available_payout_methods),
              ],
              [
                "contribution_capabilities",
                "Contribution capabilities",
                joined(data.contribution_capabilities),
              ],
            ].map(([name, label, value]) => (
              <label className="field" key={name}>
                <span>{label} · comma separated</span>
                <input name={name} defaultValue={value} />
              </label>
            ))}
            <label className="field">
              <span>Minimum verified payout</span>
              <input
                name="minimum_verified_payout"
                type="number"
                min="0"
                step="0.01"
                required
                defaultValue={data.minimum_verified_payout ?? ""}
              />
            </label>
            <label className="field">
              <span>Payout currency</span>
              <input
                name="payout_currency"
                pattern="[A-Z]{3}"
                required
                defaultValue={data.payout_currency ?? "USD"}
              />
            </label>
            <label className="field">
              <span>Maximum maintainer inactivity days</span>
              <input
                name="maximum_maintainer_inactivity_days"
                type="number"
                min="1"
                max="3650"
                required
                defaultValue={data.maximum_maintainer_inactivity_days ?? ""}
              />
            </label>
          </fieldset>
          <fieldset className="panel">
            <legend>Budgets and providers</legend>
            {[
              ["per_call_usd", "Per call USD", data.per_call_usd],
              ["per_opportunity_usd", "Per opportunity USD", data.per_opportunity_usd],
              ["daily_usd", "Daily USD", data.daily_usd],
              ["monthly_usd", "Monthly USD", data.monthly_usd],
            ].map(([name, label, value]) => (
              <label className="field" key={String(name)}>
                <span>{label}</span>
                <input
                  name={String(name)}
                  type="number"
                  min="0.000001"
                  step="0.000001"
                  required
                  defaultValue={value ?? ""}
                />
              </label>
            ))}
            <label className="field">
              <span>Retries per provider</span>
              <input
                name="max_retries_per_provider"
                type="number"
                min="0"
                max="5"
                required
                defaultValue={data.max_retries_per_provider ?? 0}
              />
            </label>
            <label className="switch-row">
              <input name="gemini_enabled" type="checkbox" defaultChecked={data.gemini.enabled} />
              <span>
                Gemini primary · {data.gemini.model} · credential{" "}
                {data.gemini.credential_configured ? "configured" : "missing"}
              </span>
            </label>
            <label className="switch-row">
              <input name="groq_enabled" type="checkbox" defaultChecked={data.groq.enabled} />
              <span>
                Groq fallback · {data.groq.model} · credential{" "}
                {data.groq.credential_configured ? "configured" : "missing"}
              </span>
            </label>
          </fieldset>
        </section>
        <button className="button button-accent" type="submit">
          Save versioned policy
        </button>
      </form>
    </ConsoleScreen>
  );
}
