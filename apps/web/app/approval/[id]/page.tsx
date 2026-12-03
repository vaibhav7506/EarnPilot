import { randomUUID } from "node:crypto";
import { decideApproval } from "../../../src/lib/actions";
import { createApiClient } from "../../../src/lib/api";
import { requireAdmin } from "../../../src/lib/auth";
import { EvidenceChip } from "../../../src/ux/primitives";
import { ConsoleScreen } from "../../../src/ux/shell";

export const dynamic = "force-dynamic";

export default async function ApprovalReviewPage({ params }: { params: Promise<{ id: string }> }) {
  const admin = await requireAdmin();
  const { id } = await params;
  const approval = await createApiClient(
    randomUUID(),
    admin.githubUserId,
  ).approvals.getApprovalApiV1ApprovalsApprovalIdGet({ approvalId: id });
  const pending = approval.status === "PENDING";
  return (
    <ConsoleScreen
      active="Opportunities"
      eyebrow="External action checkpoint"
      title="Review exact GitHub submission"
      operator={admin}
      context="Opening this page does not execute anything. Merge automation is not available."
      statusItems={[
        `Approval ${approval.status}`,
        `Expires ${approval.expires_at}`,
        "Draft PR only",
      ]}
    >
      <section className="approval-banner" aria-label="Immutable approval rule">
        <strong>Approval is bound to this exact artifact.</strong>
        <span>Any hash mismatch invalidates this request before execution.</span>
      </section>
      <section className="detail-grid">
        <article className="panel">
          <p className="eyebrow">Target</p>
          <h2>{String(approval.target.repository ?? "Manual submission package")}</h2>
          <dl className="metric-list">
            <div>
              <dt>Mode</dt>
              <dd>{String(approval.target.mode ?? "unknown")}</dd>
            </div>
            <div>
              <dt>Base</dt>
              <dd>{String(approval.target.base_branch ?? "unknown")}</dd>
            </div>
            <div>
              <dt>Branch</dt>
              <dd>{String(approval.target.branch ?? "unknown")}</dd>
            </div>
            <div>
              <dt>Estimated cost</dt>
              <dd>{String(approval.cost.estimated_usd ?? "unknown")}</dd>
            </div>
          </dl>
        </article>
        <article className="panel">
          <p className="eyebrow">Immutable evidence</p>
          <h2>Artifact fingerprint</h2>
          <code className="hash-value">{approval.artifact_sha256}</code>
          <p>{String(approval.diff_summary.files ?? "Unknown")} changed files</p>
          <EvidenceChip>{String(approval.risk.level ?? "unknown")} risk</EvidenceChip>
        </article>
      </section>
      <section className="panel">
        <h2>Requested permissions</h2>
        <p>{approval.permissions.join(" · ")}</p>
      </section>
      <section className="panel" aria-label="Decision history">
        <h2>Immutable decision history</h2>
        <ol>
          {approval.history.map((event) => (
            <li key={event.sequence}>
              <strong>{event.to_status}</strong> — {event.event_type}
            </li>
          ))}
        </ol>
      </section>
      {pending ? (
        <section className="panel" aria-label="Final approval decision">
          <h2>Final authenticated confirmation</h2>
          <form action={decideApproval} className="approval-decision-form">
            <input name="approval_id" type="hidden" value={approval.id} />
            <label className="field" htmlFor="decision-reason">
              <span>Decision note</span>
              <textarea id="decision-reason" name="reason" rows={3} />
            </label>
            <label className="confirmation-check">
              <input name="final_confirmation" required type="checkbox" value="confirmed" />
              <span>I reviewed the target, permissions, risk, cost and exact artifact hash.</span>
            </label>
            <div className="action-row">
              <button
                className="button button-danger"
                formNoValidate
                name="decision"
                type="submit"
                value="reject"
              >
                Reject
              </button>
              <button
                className="button button-accent"
                name="decision"
                type="submit"
                value="approve"
              >
                Approve exact artifact
              </button>
            </div>
          </form>
        </section>
      ) : null}
    </ConsoleScreen>
  );
}
