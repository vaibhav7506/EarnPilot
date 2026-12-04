/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type SourceHealthResponse = {
    consecutive_failures: number;
    last_attempt_at: (string | null);
    last_error_code: (string | null);
    last_failure_at: (string | null);
    last_success_at: (string | null);
    rate_limit_remaining: (number | null);
    rate_limit_reset_at: (string | null);
    source: string;
    status: string;
};

