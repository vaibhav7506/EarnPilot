/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type CostResponse = {
    attempt_number: number;
    cached_input_tokens: number;
    duration_ms: number;
    error_code: (string | null);
    estimated_cost_usd: string;
    fallback_reason: (string | null);
    id: string;
    input_tokens: number;
    model: string;
    output_tokens: number;
    pricing_snapshot_ids: Array<string>;
    provider: string;
    requested_at: string;
    status: string;
};

