/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type DashboardSettingsUpdate = {
    available_payout_methods: Array<string>;
    available_platforms: Array<string>;
    contribution_capabilities: Array<string>;
    daily_usd: (number | string);
    excluded_stacks: Array<string>;
    expected_version: number;
    gemini_enabled: boolean;
    groq_enabled: boolean;
    max_retries_per_provider: number;
    maximum_maintainer_inactivity_days: number;
    minimum_verified_payout: (number | string);
    monthly_usd: (number | string);
    payout_currency: string;
    per_call_usd: (number | string);
    per_opportunity_usd: (number | string);
    skills: Array<string>;
};

