/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type DecisionEventResponse = {
    actor_id: string;
    actor_type: string;
    event_type: string;
    from_status: (string | null);
    metadata_json: Record<string, any>;
    occurred_at: string;
    reason: (string | null);
    sequence: number;
    to_status: string;
};

