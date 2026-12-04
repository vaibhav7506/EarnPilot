/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type ResearchCostResponse = {
    cost_kind: string;
    duration_ms: number;
    error_code: (string | null);
    estimated_cost_usd: string;
    fallback_reason: (string | null);
    model_or_service: string;
    operation: string;
    pricing_snapshot: Record<string, any>;
    provider: string;
    status: string;
    usage: Record<string, any>;
};

