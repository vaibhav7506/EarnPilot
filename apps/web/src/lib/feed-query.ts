import type { FeedQuery } from "../ux/dashboard-screens";

const states = new Set([
  "DISCOVERED",
  "NORMALIZED",
  "INELIGIBLE",
  "ELIGIBLE",
  "SCORING",
  "SCORED",
  "SHORTLISTED",
  "SELECTED",
  "PLANNING",
  "PLAN_READY",
  "EXECUTING",
  "EXECUTION_FAILED",
  "REVIEW_READY",
  "APPROVAL_PENDING",
  "APPROVED",
  "REJECTED",
  "SUBMITTING",
  "SUBMITTED",
  "UNDER_REVIEW",
  "ACCEPTED",
  "MERGED",
  "PAID",
  "CLOSED_UNPAID",
  "ABANDONED",
  "STALE",
]);
const triageStatuses = new Set(["NONE", "SHORTLISTED", "REJECTED"]);
const freshnessValues = new Set(["current", "stale", "unknown"]);
const sortValues = new Set(["updated", "score", "cost", "effort"]);
const orderValues = new Set(["asc", "desc"]);

const one = (value: string | string[] | undefined) => (Array.isArray(value) ? value[0] : value);
const nonBlank = (value: string | undefined) => {
  const normalized = value?.trim();
  return normalized ? normalized : undefined;
};
const member = (value: string | undefined, allowed: Set<string>) =>
  value && allowed.has(value) ? value : undefined;

export function normalizeFeedQuery(raw: Record<string, string | string[] | undefined>): FeedQuery {
  const state = nonBlank(one(raw.state));
  const triage = nonBlank(one(raw.triage));
  const freshness = nonBlank(one(raw.freshness));
  const sort = nonBlank(one(raw.sort));
  const order = nonBlank(one(raw.order));
  return {
    q: nonBlank(one(raw.q)),
    state: member(state, states),
    triage: member(triage, triageStatuses),
    freshness: member(freshness, freshnessValues),
    sort: member(sort, sortValues) ?? "updated",
    order: member(order, orderValues) ?? "desc",
    cursor: nonBlank(one(raw.cursor)),
  };
}
