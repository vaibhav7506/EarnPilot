/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { EligibilityEvidenceResponse } from './EligibilityEvidenceResponse';
export type EligibilityResponse = {
    eligible: boolean;
    evidence: Record<string, any>;
    explanation: string;
    facts: Array<EligibilityEvidenceResponse>;
    id: string;
    reason_code: string;
};

