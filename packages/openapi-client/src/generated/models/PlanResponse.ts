/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type PlanResponse = {
    commands: Array<Array<string>>;
    content_hash: string;
    context_hash: string;
    created_at: string;
    id: string;
    objective: string;
    opportunity_id: string;
    plan_markdown: string;
    proposed_patch: string;
    review_findings: Array<Record<string, any>>;
    reviewed_at: (string | null);
    snapshot_sha256: string;
    status: string;
    version: number;
};

