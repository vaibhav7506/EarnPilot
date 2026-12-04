/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { OpportunityState } from './OpportunityState';
export type OpportunityResponse = {
    canonical_url: string;
    created_at: string;
    external_id: string;
    id: string;
    normalized_data: Record<string, any>;
    organization: (string | null);
    repository: (string | null);
    state: OpportunityState;
    title: string;
    updated_at: string;
    version: number;
};

