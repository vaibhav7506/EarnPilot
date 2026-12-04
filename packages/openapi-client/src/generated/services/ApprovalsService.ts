/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ApprovalCreate } from '../models/ApprovalCreate';
import type { ApprovalDecision } from '../models/ApprovalDecision';
import type { ApprovalResponse } from '../models/ApprovalResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class ApprovalsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Request Approval
     * @returns ApprovalResponse Successful Response
     * @throws ApiError
     */
    public requestApprovalApiV1ApprovalsOpportunitiesOpportunityIdPost({
        opportunityId,
        idempotencyKey,
        requestBody,
    }: {
        opportunityId: string,
        idempotencyKey: string,
        requestBody: ApprovalCreate,
    }): CancelablePromise<ApprovalResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/approvals/opportunities/{opportunity_id}',
            path: {
                'opportunity_id': opportunityId,
            },
            headers: {
                'Idempotency-Key': idempotencyKey,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Approval
     * @returns ApprovalResponse Successful Response
     * @throws ApiError
     */
    public getApprovalApiV1ApprovalsApprovalIdGet({
        approvalId,
    }: {
        approvalId: string,
    }): CancelablePromise<ApprovalResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/approvals/{approval_id}',
            path: {
                'approval_id': approvalId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Final Decision
     * @returns ApprovalResponse Successful Response
     * @throws ApiError
     */
    public finalDecisionApiV1ApprovalsApprovalIdDecisionPost({
        approvalId,
        idempotencyKey,
        requestBody,
    }: {
        approvalId: string,
        idempotencyKey: string,
        requestBody: ApprovalDecision,
    }): CancelablePromise<ApprovalResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/approvals/{approval_id}/decision',
            path: {
                'approval_id': approvalId,
            },
            headers: {
                'Idempotency-Key': idempotencyKey,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
