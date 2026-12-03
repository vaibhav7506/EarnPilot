/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { OpportunityState } from './OpportunityState';
export type AuditEventResponse = {
    actor_id: string;
    actor_type: string;
    event_type: string;
    from_state: (OpportunityState | null);
    id: string;
    occurred_at: string;
    payload: Record<string, any>;
    request_id: string;
    sequence: number;
    to_state: (OpportunityState | null);
    trace_id: string;
};

