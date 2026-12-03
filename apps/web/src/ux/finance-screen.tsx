import type {
  FinancePolicyResponse,
  FinancialResponse,
  MonthlyAnalyticsResponse,
  ReminderResponse,
} from "@earnpilot/openapi-client";
import { updateComplianceReminder, updateFinancePolicy } from "../lib/actions";
import type { AdminSession } from "../lib/auth";
import { Button, CostBadge, EmptyState, EvidenceChip } from "./primitives";
import { PrintButton } from "./print-button";
import { ConsoleScreen } from "./shell";

const reviewStatuses = [
  "unreviewed",
  "review requested",
  "CA confirmed",
  "not applicable per recorded advice",
] as const;

const inr = (value: string | null) =>
  value === null
    ? "Unknown"
    : new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 2,
      }).format(Number(value));

const date = (value: string | null) =>
  value
    ? new Intl.DateTimeFormat("en-IN", { dateStyle: "medium" }).format(new Date(value))
    : "Unknown";

export function FinanceWorkspaceScreen({
  analytics,
  policy,
  records,
  reminders,
  admin,
}: {
  analytics: MonthlyAnalyticsResponse;
  policy: FinancePolicyResponse;
  records: FinancialResponse[];
  reminders: ReminderResponse[];
  admin: AdminSession;
}) {
  return (
    <ConsoleScreen
      active="Finance"
      eyebrow="Economic evidence"
      title="Outcomes, finance and compliance records"
      operator={admin}
      context="Facts and configurable reminders only. This workspace does not determine tax, GST, FEMA obligations, or required forms."
      statusItems={[
        `${analytics.month} reporting period`,
        `${records.length} financial records`,
        `${reminders.filter((item) => item.review_status === "review requested").length} reviews requested`,
      ]}
    >
      <section className="legal-boundary" aria-label="Legal and tax boundary">
        <strong>Accountant review boundary</strong>
        <span>
          Tax provisions are planning estimates, not tax liability. Thresholds and reminders must be
          confirmed by a qualified Indian CA. No return or government form is filed here.
        </span>
      </section>

      <section className="finance-toolbar" aria-label="Reporting controls">
        <form method="get">
          <label className="field">
            <span>Reporting month</span>
            <input name="month" type="month" defaultValue={analytics.month} />
          </label>
          <Button type="submit">Change period</Button>
        </form>
        <div className="button-row">
          <Button href={`/finance/export?month=${analytics.month}`}>Export accountant CSV</Button>
          <PrintButton />
        </div>
      </section>

      <section className="metric-grid" aria-label="Monthly economics">
        {[
          ["Confirmed revenue", inr(analytics.confirmed_revenue_inr), "Credited payments only"],
          [
            "Pending revenue",
            inr(analytics.pending_revenue_inr),
            `${analytics.pending_revenue_unknown_count} pending values unknown`,
          ],
          ["Direct costs", inr(analytics.direct_costs_inr), "Recorded fees and costs"],
          ["Allocated infra", inr(analytics.allocated_infra_inr), "Configurable allocation"],
          [
            "Tax provision",
            inr(analytics.tax_provision_estimate_inr),
            analytics.tax_provision_basis,
          ],
          ["Net profit estimate", inr(analytics.net_profit_estimate_inr), "Not earned-income copy"],
          ["Human hours", analytics.human_hours, "Recorded effort"],
          [
            "Effective hourly rate",
            inr(analytics.effective_hourly_rate_inr),
            "Net estimate divided by recorded hours",
          ],
        ].map(([label, value, note]) => (
          <article className="metric" key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
            <small>{note}</small>
          </article>
        ))}
      </section>

      <section className="panel conversion-panel" aria-label="Conversion performance">
        <h2>Conversion and unit economics</h2>
        <dl className="definition-list">
          <div>
            <dt>Submitted opportunities</dt>
            <dd>{analytics.submitted_opportunities}</dd>
          </div>
          <div>
            <dt>Paid opportunities</dt>
            <dd>{analytics.paid_opportunities}</dd>
          </div>
          <div>
            <dt>Submission to paid</dt>
            <dd>
              {analytics.submission_to_paid_rate === null
                ? "Unknown"
                : `${(Number(analytics.submission_to_paid_rate) * 100).toFixed(1)}%`}
            </dd>
          </div>
          <div>
            <dt>Cost per paid opportunity</dt>
            <dd>{inr(analytics.cost_per_paid_opportunity_inr)}</dd>
          </div>
        </dl>
        {analytics.unconverted_cost_count > 0 && (
          <p role="alert">
            {analytics.unconverted_cost_count} non-INR cost records remain excluded until a
            documented conversion is available.
          </p>
        )}
      </section>

      <section className="table-panel finance-records" aria-labelledby="financial-records-title">
        <header>
          <div>
            <p>Payment ledger</p>
            <h2 id="financial-records-title">Financial records</h2>
          </div>
          <EvidenceChip>Immutable document hashes</EvidenceChip>
        </header>
        {records.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Invoice / payer</th>
                  <th>Status</th>
                  <th>Gross</th>
                  <th>INR credited</th>
                  <th>FX evidence</th>
                  <th>Credit date</th>
                </tr>
              </thead>
              <tbody>
                {records.map((record) => (
                  <tr key={record.id}>
                    <td>
                      {record.invoice_reference ?? "Unknown reference"}
                      <small>{record.payer_name}</small>
                    </td>
                    <td>
                      <CostBadge>{record.payment_status}</CostBadge>
                    </td>
                    <td>
                      {record.original_currency} {Number(record.gross_amount).toFixed(2)}
                    </td>
                    <td>{inr(record.inr_credited)}</td>
                    <td>
                      {record.original_currency === "INR"
                        ? "Not required"
                        : (record.exchange_rate_source ?? "Unknown")}
                      <small>{record.documents?.length ?? 0} evidence hash(es)</small>
                    </td>
                    <td>{date(record.credit_date)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState />
        )}
      </section>

      <section className="settings-grid finance-configuration">
        <form action={updateFinancePolicy} className="panel">
          <input type="hidden" name="expected_version" value={policy.version} />
          <input
            type="hidden"
            name="reminder_configuration"
            value={JSON.stringify(policy.reminder_configuration)}
          />
          <h2>Configurable planning policy</h2>
          <label className="field">
            <span>Tax provision estimate percent</span>
            <input
              name="tax_provision_percent"
              type="number"
              min="0"
              max="100"
              step="0.0001"
              defaultValue={policy.tax_provision_percent ?? ""}
            />
          </label>
          <label className="field">
            <span>Monthly allocated infrastructure (INR)</span>
            <input
              name="monthly_allocated_infra_inr"
              type="number"
              min="0"
              step="0.01"
              required
              defaultValue={policy.monthly_allocated_infra_inr}
            />
          </label>
          <label className="field">
            <span>Review status</span>
            <select name="advice_status" defaultValue={policy.advice_status}>
              {reviewStatuses.map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Recorded CA advice reference</span>
            <input name="advice_reference" defaultValue={policy.advice_reference ?? ""} />
          </label>
          <p>{policy.disclaimer}</p>
          <Button tone="accent" type="submit">
            Save policy
          </Button>
        </form>

        <section className="panel reminder-stack" aria-labelledby="reminders-title">
          <h2 id="reminders-title">Compliance reminders</h2>
          {reminders.length ? (
            reminders.map((reminder) => (
              <form action={updateComplianceReminder} className="reminder-row" key={reminder.id}>
                <input type="hidden" name="reminder_id" value={reminder.id} />
                <input type="hidden" name="expected_version" value={reminder.version} />
                <strong>{reminder.category}</strong>
                <span>Due {date(reminder.due_at)}</span>
                <label className="field">
                  <span>Review status</span>
                  <select name="review_status" defaultValue={reminder.review_status}>
                    {reviewStatuses.map((item) => (
                      <option key={item}>{item}</option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  <span>Advice reference</span>
                  <input name="advice_reference" defaultValue={reminder.advice_reference ?? ""} />
                </label>
                <label className="field">
                  <span>Accountant-reviewed notes</span>
                  <input name="notes" defaultValue={reminder.notes ?? ""} />
                </label>
                <Button type="submit">Update reminder</Button>
              </form>
            ))
          ) : (
            <EmptyState />
          )}
        </section>
      </section>
    </ConsoleScreen>
  );
}
