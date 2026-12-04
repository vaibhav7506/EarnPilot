/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type MonthlyAnalyticsResponse = {
    allocated_infra_inr: string;
    confirmed_revenue_inr: string;
    cost_per_paid_opportunity_inr: (string | null);
    direct_costs_inr: string;
    effective_hourly_rate_inr: (string | null);
    human_hours: string;
    legal_determination: boolean;
    month: string;
    net_profit_estimate_inr: string;
    paid_opportunities: number;
    pending_revenue_inr: string;
    pending_revenue_unknown_count: number;
    submission_to_paid_rate: (string | null);
    submitted_opportunities: number;
    tax_provision_basis: string;
    tax_provision_estimate_inr: string;
    unconverted_cost_count: number;
};

