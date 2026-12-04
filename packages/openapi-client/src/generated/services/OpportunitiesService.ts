/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AuditHistoryResponse } from '../models/AuditHistoryResponse';
import type { OpportunityPage } from '../models/OpportunityPage';
import type { OpportunityResponse } from '../models/OpportunityResponse';
import type { TransitionRequest } from '../models/TransitionRequest';
import type { TransitionResponse } from '../models/TransitionResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class OpportunitiesService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * List Opportunities
     * @returns OpportunityPage Successful Response
     * @throws ApiError
     */
    public listOpportunities({
        cursor,
        limit = 25,
    }: {
        cursor?: (string | null),
        limit?: number,
    }): CancelablePromise<OpportunityPage> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/opportunities',
            query: {
                'cursor': cursor,
                'limit': limit,
            },
            errors: {
                422: `Unprocessable Content`,
            },
        });
    }
    /**
     * Get Opportunity
     * @returns OpportunityResponse Successful Response
     * @throws ApiError
     */
    public getOpportunity({
        opportunityId,
    }: {
        opportunityId: string,
    }): CancelablePromise<OpportunityResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/opportunities/{opportunity_id}',
            path: {
                'opportunity_id': opportunityId,
            },
            errors: {
                404: `Not Found`,
                422: `Unprocessable Content`,
            },
        });
    }
    /**
     * Audit History
     * @returns AuditHistoryResponse Successful Response
     * @throws ApiError
     */
    public listOpportunityAuditEvents({
        opportunityId,
    }: {
        opportunityId: string,
    }): CancelablePromise<AuditHistoryResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/opportunities/{opportunity_id}/audit-events',
            path: {
                'opportunity_id': opportunityId,
            },
            errors: {
                404: `Not Found`,
                422: `Unprocessable Content`,
            },
        });
    }
    /**
     * Transition
     * @returns TransitionResponse Successful Response
     * @throws ApiError
     */
    public transitionOpportunity({
        opportunityId,
        idempotencyKey,
        xActorId,
        requestBody,
        xActorType = 'human',
    }: {
        opportunityId: string,
        idempotencyKey: string,
        xActorId: string,
        requestBody: TransitionRequest,
        xActorType?: string,
    }): CancelablePromise<TransitionResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/opportunities/{opportunity_id}/transitions',
            path: {
                'opportunity_id': opportunityId,
            },
            headers: {
                'Idempotency-Key': idempotencyKey,
                'X-Actor-Id': xActorId,
                'X-Actor-Type': xActorType,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                404: `Not Found`,
                409: `Conflict`,
                422: `Unprocessable Content`,
            },
        });
    }
}
