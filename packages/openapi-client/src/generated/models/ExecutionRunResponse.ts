/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type ExecutionRunResponse = {
    created_at: string;
    execution_plan_id?: (string | null);
    finished_at: (string | null);
    id: string;
    opportunity_id: string;
    policy_hash?: (string | null);
    provider: string;
    result_summary: (Record<string, any> | null);
    runner_image_digest?: (string | null);
    security_summary?: (Record<string, any> | null);
    snapshot_sha256?: (string | null);
    started_at: (string | null);
    status: string;
    updated_at: string;
};

