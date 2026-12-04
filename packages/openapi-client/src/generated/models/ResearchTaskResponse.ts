/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ResearchCitationResponse } from './ResearchCitationResponse';
import type { ResearchCostResponse } from './ResearchCostResponse';
import type { ResearchSourceResponse } from './ResearchSourceResponse';
export type ResearchTaskResponse = {
    artifact_id: (string | null);
    artifact_sha256: (string | null);
    citations: Array<ResearchCitationResponse>;
    costs: Array<ResearchCostResponse>;
    execution_run_id: (string | null);
    external_writes?: boolean;
    id: string;
    lifecycle: Array<string>;
    question: string;
    report: (Record<string, any> | null);
    research_plan: (Record<string, any> | null);
    skill_run_id: string;
    sources: Array<ResearchSourceResponse>;
    status: string;
    total_estimated_cost_usd: string;
};

