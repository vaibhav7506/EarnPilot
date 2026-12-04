/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ReviewStatus } from './ReviewStatus';
export type FinancePolicyUpdate = {
    advice_reference?: (string | null);
    advice_status: ReviewStatus;
    expected_version: number;
    monthly_allocated_infra_inr: (number | string);
    reminder_configuration: Record<string, number>;
    tax_provision_percent?: (number | string | null);
};

