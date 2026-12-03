/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { DecisionEventResponse } from './DecisionEventResponse';
export type ApprovalResponse = {
    action_type: string;
    artifact_id: string;
    artifact_sha256: string;
    cost: Record<string, any>;
    decided_at: (string | null);
    decision_reason: (string | null);
    diff_summary: Record<string, any>;
    expires_at: string;
    history: Array<DecisionEventResponse>;
    id: string;
    opportunity_id: string;
    permissions: Array<string>;
    replayed?: boolean;
    risk: Record<string, any>;
    status: string;
    target: Record<string, any>;
};

