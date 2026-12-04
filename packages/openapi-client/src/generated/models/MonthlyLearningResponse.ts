/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { CohortResponse } from './CohortResponse';
import type { WeightProposalResponse } from './WeightProposalResponse';
export type MonthlyLearningResponse = {
    automatic_weight_application: boolean;
    cohorts: Array<CohortResponse>;
    generated_at: string;
    historical_scores_mutated: boolean;
    input_hash: string;
    metrics: Record<string, (number | string | null)>;
    month: string;
    period_end: string;
    reasons: Array<string>;
    recommendation: MonthlyLearningResponse.recommendation;
    rules: Record<string, (number | null)>;
    rules_version: number;
    weight_proposal: (WeightProposalResponse | null);
};
export namespace MonthlyLearningResponse {
    export enum recommendation {
        CONTINUE = 'CONTINUE',
        CONTINUE_WITH_NARROWER_SCOPE = 'CONTINUE WITH NARROWER SCOPE',
        ADJUST_SCORING = 'ADJUST SCORING',
        CHANGE_PRIMARY_SOURCE = 'CHANGE PRIMARY SOURCE',
        FOCUS_ON_A_DIFFERENT_TECHNOLOGY = 'FOCUS ON A DIFFERENT TECHNOLOGY',
        PAUSE_AND_COLLECT_MORE_DATA = 'PAUSE AND COLLECT MORE DATA',
        PIVOT_TO_OPEN_SOURCE_REPUTATION_COPILOT = 'PIVOT TO OPEN-SOURCE REPUTATION COPILOT',
        STOP = 'STOP',
    }
}

