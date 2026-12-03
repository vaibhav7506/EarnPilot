import type { MonthlyLearningResponse } from "@earnpilot/openapi-client";
import type { AdminSession } from "../lib/auth";
import { CostBadge, EvidenceChip } from "./primitives";
import { ConsoleScreen } from "./shell";

const number = (value: number | string | null | undefined, suffix = "") =>
  value === null || value === undefined
    ? "Unknown"
    : `${new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(Number(value))}${suffix}`;

const percentage = (value: number | string | null | undefined) =>
  value === null || value === undefined ? "Unknown" : number(Number(value) * 100, "%");

export function LearningReportScreen({
  report,
  admin,
}: {
  report: MonthlyLearningResponse;
  admin: AdminSession;
}) {
  const proposal = report.weight_proposal;
  return (
    <ConsoleScreen
      active="Analytics"
      eyebrow="Bounded outcome learning"
      title="Monthly decision report"
      operator={admin}
      context="Recorded outcomes are compared with immutable historical predictions. Suggestions never alter scoring automatically."
      statusItems={[
        `${report.month} decision period`,
        `Input ${report.input_hash.slice(0, 12)}`,
        proposal ? "Weight proposal requires approval" : "No weight proposal at this sample size",
      ]}
    >
      <section className="decision-callout" aria-labelledby="monthly-recommendation">
        <p>Configured recommendation</p>
        <h2 id="monthly-recommendation">{report.recommendation}</h2>
        <ul>
          {report.reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      </section>

      <section className="metric-grid" aria-label="Learning metrics">
        {[
          ["Historical sample", number(report.metrics.historical_sample_size), "Scored records"],
          ["Completed sample", number(report.metrics.completed_sample_size), "Recorded outcomes or effort"],
          ["Acceptance rate", percentage(report.metrics.acceptance_rate), "Unknown when no completed sample"],
          ["Effort error", percentage(report.metrics.mean_absolute_percentage_effort_error), "Mean absolute percentage error"],
          ["Effective hourly rate", number(report.metrics.effective_hourly_rate_inr, " INR/h"), "Confirmed payout and recorded hours only"],
          ["Model-cost share", percentage(report.metrics.model_cost_share), String(report.metrics.model_cost_share_basis)],
        ].map(([label, value, note]) => (
          <article className="metric" key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
            <small>{note}</small>
          </article>
        ))}
      </section>

      <section className="panel" aria-labelledby="cohort-title">
        <header className="section-header">
          <div>
            <h2 id="cohort-title">Outcome comparison</h2>
            <p>Platform, organization, repository, technology, task, score and competition cohorts.</p>
          </div>
          <EvidenceChip>{report.cohorts.length} evidence cohorts</EvidenceChip>
        </header>
        {report.cohorts.length ? (
          <div className="table-panel">
            <table>
              <thead>
                <tr>
                  <th>Dimension</th>
                  <th>Value</th>
                  <th>Sample</th>
                  <th>Acceptance</th>
                  <th>Effort error</th>
                  <th>Payout error</th>
                  <th>Hourly rate</th>
                </tr>
              </thead>
              <tbody>
                {report.cohorts.map((cohort) => (
                  <tr key={`${cohort.dimension}:${cohort.value}`}>
                    <td>{cohort.dimension.replaceAll("_", " ")}</td>
                    <td>{cohort.value}</td>
                    <td>{cohort.sample_size}</td>
                    <td>{percentage(cohort.acceptance_rate)}</td>
                    <td>{percentage(cohort.mean_absolute_percentage_effort_error)}</td>
                    <td>{percentage(cohort.mean_absolute_percentage_payout_error)}</td>
                    <td>{number(cohort.effective_hourly_rate_inr, " INR/h")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="quiet-state">No completed scored outcomes are available for comparison.</p>
        )}
      </section>

      <section className="panel proposal-panel" aria-labelledby="proposal-title">
        <header className="section-header">
          <div>
            <h2 id="proposal-title">Scoring-weight proposal</h2>
            <p>Simulation only. There is deliberately no apply action on this screen or API.</p>
          </div>
          <CostBadge>{proposal ? `${proposal.sample_size} samples` : "Insufficient sample"}</CostBadge>
        </header>
        {proposal ? (
          <>
            <dl className="definition-list">
              <div>
                <dt>Bounded adjustment</dt>
                <dd>
                  {Object.entries(proposal.bounded_adjustments)
                    .map(([key, value]) => `${key.replaceAll("_", " ")} ${value > 0 ? "+" : ""}${value}`)
                    .join(", ")}
                </dd>
              </div>
              <div>
                <dt>Uncertainty</dt>
                <dd>{percentage(proposal.uncertainty)}</dd>
              </div>
              <div>
                <dt>Overfitting risk</dt>
                <dd>{proposal.overfitting_risk}</dd>
              </div>
              <div>
                <dt>Historical simulation</dt>
                <dd>Same-sample top-quartile comparison; not a holdout test</dd>
              </div>
            </dl>
            <aside className="approval-banner" aria-label="Learning approval boundary">
              <strong>Approval is required for any future rubric version.</strong>
              <span>{proposal.rollback_path}</span>
            </aside>
          </>
        ) : (
          <p className="quiet-state">
            More completed accepted and rejected outcomes are required before proposing a change.
          </p>
        )}
      </section>
    </ConsoleScreen>
  );
}
