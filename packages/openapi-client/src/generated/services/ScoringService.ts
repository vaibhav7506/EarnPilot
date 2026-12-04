/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { CostResponse } from '../models/CostResponse';
import type { EligibilityResponse } from '../models/EligibilityResponse';
import type { ScoreResponse } from '../models/ScoreResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class ScoringService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Costs
     * @returns CostResponse Successful Response
     * @throws ApiError
     */
    public listOpportunityScoringCosts({
        opportunityId,
    }: {
        opportunityId: string,
    }): CancelablePromise<Array<CostResponse>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/opportunities/{opportunity_id}/costs',
            path: {
                'opportunity_id': opportunityId,
            },
            errors: {
                404: `Not Found`,
                422: `Validation Error`,
            },
        });
    }
    /**
     * Eligibility
     * @returns EligibilityResponse Successful Response
     * @throws ApiError
     */
    public getOpportunityEligibility({
        opportunityId,
    }: {
        opportunityId: string,
    }): CancelablePromise<EligibilityResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/opportunities/{opportunity_id}/eligibility',
            path: {
                'opportunity_id': opportunityId,
            },
            errors: {
                404: `Not Found`,
                422: `Validation Error`,
            },
        });
    }
    /**
     * Latest Score
     * @returns ScoreResponse Successful Response
     * @throws ApiError
     */
    public getLatestOpportunityScore({
        opportunityId,
    }: {
        opportunityId: string,
    }): CancelablePromise<ScoreResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/opportunities/{opportunity_id}/scores/latest',
            path: {
                'opportunity_id': opportunityId,
            },
            errors: {
                404: `Not Found`,
                422: `Validation Error`,
            },
        });
    }
}
