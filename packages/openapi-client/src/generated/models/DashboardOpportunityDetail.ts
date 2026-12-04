/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { DashboardOpportunity } from './DashboardOpportunity';
import type { EligibilityFactRecord } from './EligibilityFactRecord';
import type { EvidenceRecord } from './EvidenceRecord';
export type DashboardOpportunityDetail = {
    eligibility_facts: Array<EligibilityFactRecord>;
    evidence: Array<EvidenceRecord>;
    normalized_data: Record<string, any>;
    opportunity: DashboardOpportunity;
    request_costs: Array<Record<string, any>>;
    score: (Record<string, any> | null);
    score_model: (string | null);
    score_provider: (string | null);
    score_risk_flags: Array<string>;
};

