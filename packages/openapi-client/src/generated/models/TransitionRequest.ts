/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { OpportunityState } from './OpportunityState';
export type TransitionRequest = {
    expected_version: number;
    reason?: (string | null);
    target_state: OpportunityState;
};

