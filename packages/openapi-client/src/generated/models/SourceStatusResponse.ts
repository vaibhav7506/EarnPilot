/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { SourceHealthResponse } from './SourceHealthResponse';
import type { SourcePollSummary } from './SourcePollSummary';
export type SourceStatusResponse = {
    health: SourceHealthResponse;
    last_poll: (SourcePollSummary | null);
};

