/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { OutcomeType } from './OutcomeType';
export type OutcomeCreate = {
    evidence_sha256?: (string | null);
    external_reference?: (string | null);
    facts?: Record<string, any>;
    occurred_at: string;
    outcome_type: OutcomeType;
};

