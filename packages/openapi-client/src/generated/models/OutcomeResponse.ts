/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type OutcomeResponse = {
    evidence_sha256: (string | null);
    external_reference: (string | null);
    facts: Record<string, any>;
    id: string;
    observed_at: string;
    occurred_at: string;
    opportunity_id: string;
    outcome_id: string;
    outcome_type: string;
    payload_sha256: string;
    provider: (string | null);
    provider_event_id: (string | null);
    replayed?: boolean;
    source: string;
};

