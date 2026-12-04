/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ProviderSetting } from './ProviderSetting';
export type DashboardSettings = {
    available_payout_methods: Array<string>;
    available_platforms: Array<string>;
    configured: boolean;
    contribution_capabilities: Array<string>;
    daily_usd: (string | null);
    excluded_stacks: Array<string>;
    gemini: ProviderSetting;
    groq: ProviderSetting;
    max_retries_per_provider: (number | null);
    maximum_maintainer_inactivity_days: (number | null);
    minimum_verified_payout: (string | null);
    monthly_usd: (string | null);
    payout_currency: (string | null);
    per_call_usd: (string | null);
    per_opportunity_usd: (string | null);
    skills: Array<string>;
    version: number;
};

