export type OpportunityState = "Open" | "Pending evidence" | "Claimed" | "Stale";

export type OpportunityFixture = {
  id: string;
  title: string;
  organization: string;
  stack: string[];
  state: OpportunityState;
  estimate: string;
  reward: string;
  deadline: string;
  confidence: number;
  stale: boolean;
  evidence: string;
  cost: string;
  score: {
    fit: number;
    clarity: number;
    competition: number;
    payout: number;
  };
};

export const reviewItem: OpportunityFixture = {
  id: "opp-1482",
  title: "Add typed webhook retry diagnostics",
  organization: "LedgerBase",
  stack: ["TypeScript", "FastAPI", "PostgreSQL"],
  state: "Open",
  estimate: "Estimated value: USD 420",
  reward: "Pending verification",
  deadline: "Unknown",
  confidence: 82,
  stale: false,
  evidence: "Maintainer response 11h ago",
  cost: "Likely effort: 5-7h",
  score: { fit: 5, clarity: 4, competition: 3, payout: 4 },
};

export const opportunities: OpportunityFixture[] = [
  reviewItem,
  {
    id: "opp-1209",
    title: "Normalize worker logs for failed imports",
    organization: "Buildwright",
    stack: ["Python", "SQLAlchemy", "Docker"],
    state: "Pending evidence",
    estimate: "Estimated value: INR 18k-24k",
    reward: "Evidence pending",
    deadline: "2026-08-04",
    confidence: 68,
    stale: true,
    evidence: "Reward page last checked 5d ago",
    cost: "Likely effort: 3-5h",
    score: { fit: 4, clarity: 3, competition: 4, payout: 3 },
  },
  {
    id: "opp-1094",
    title: "Improve generated API client examples",
    organization: "TypedFlow",
    stack: ["OpenAPI", "React", "Docs"],
    state: "Claimed",
    estimate: "Estimated value: unknown",
    reward: "Unknown",
    deadline: "Unknown",
    confidence: 41,
    stale: false,
    evidence: "Existing assignee present",
    cost: "Likely effort: unknown",
    score: { fit: 3, clarity: 4, competition: 1, payout: 1 },
  },
];

export const activity = [
  "Neon migration evidence verified",
  "R2 validation deferred by operator",
  "Opportunity evidence refreshed from public issue",
  "Approval review prepared, not submitted",
] as const;
