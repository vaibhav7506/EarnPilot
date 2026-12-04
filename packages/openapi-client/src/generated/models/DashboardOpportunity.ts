/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type DashboardOpportunity = {
    canonical_url: string;
    eligibility_reason: (string | null);
    eligible: (boolean | null);
    estimated_hours_likely: (string | null);
    estimated_value_amount: (string | null);
    estimated_value_currency: (string | null);
    freshness: DashboardOpportunity.freshness;
    id: string;
    llm_cost_usd: string;
    organization: (string | null);
    repository: (string | null);
    source_captured_at: (string | null);
    state: string;
    title: string;
    total_score: (string | null);
    triage_status: string;
    triage_version: number;
    uncertainty: (string | null);
    updated_at: string;
    version: number;
};
export namespace DashboardOpportunity {
    export enum freshness {
        CURRENT = 'current',
        STALE = 'stale',
        UNKNOWN = 'unknown',
    }
}

