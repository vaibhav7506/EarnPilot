/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ArtifactResponse } from '../models/ArtifactResponse';
import type { ExecutionRunResponse } from '../models/ExecutionRunResponse';
import type { PlanCreateRequest } from '../models/PlanCreateRequest';
import type { PlanMutationResponse } from '../models/PlanMutationResponse';
import type { PlanResponse } from '../models/PlanResponse';
import type { PlanReviewRequest } from '../models/PlanReviewRequest';
import type { ProductionRunCreate } from '../models/ProductionRunCreate';
import type { ProductionRunResponse } from '../models/ProductionRunResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class ExecutionService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Plan
     * @returns PlanMutationResponse Successful Response
     * @throws ApiError
     */
    public createPlanApiV1ExecutionOpportunitiesOpportunityIdPlansPost({
        opportunityId,
        idempotencyKey,
        requestBody,
    }: {
        opportunityId: string,
        idempotencyKey: string,
        requestBody: PlanCreateRequest,
    }): CancelablePromise<PlanMutationResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/execution/opportunities/{opportunity_id}/plans',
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
     * Get Plan
     * @returns PlanResponse Successful Response
     * @throws ApiError
     */
    public getPlanApiV1ExecutionPlansPlanIdGet({
        planId,
    }: {
        planId: string,
    }): CancelablePromise<PlanResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/execution/plans/{plan_id}',
            path: {
                'plan_id': planId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Production Run
     * @returns ProductionRunResponse Successful Response
     * @throws ApiError
     */
    public createProductionRunApiV1ExecutionPlansPlanIdProductionRunsPost({
        planId,
        idempotencyKey,
        requestBody,
    }: {
        planId: string,
        idempotencyKey: string,
        requestBody: ProductionRunCreate,
    }): CancelablePromise<ProductionRunResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/execution/plans/{plan_id}/production-runs',
            path: {
                'plan_id': planId,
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
     * Review Execution Plan
     * @returns PlanMutationResponse Successful Response
     * @throws ApiError
     */
    public reviewExecutionPlanApiV1ExecutionPlansPlanIdReviewPost({
        planId,
        idempotencyKey,
        requestBody,
    }: {
        planId: string,
        idempotencyKey: string,
        requestBody: PlanReviewRequest,
    }): CancelablePromise<PlanMutationResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/execution/plans/{plan_id}/review',
            path: {
                'plan_id': planId,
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
     * Get Execution Run
     * @returns ExecutionRunResponse Successful Response
     * @throws ApiError
     */
    public getExecutionRunApiV1ExecutionRunsRunIdGet({
        runId,
    }: {
        runId: string,
    }): CancelablePromise<ExecutionRunResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/execution/runs/{run_id}',
            path: {
                'run_id': runId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Execution Artifacts
     * @returns ArtifactResponse Successful Response
     * @throws ApiError
     */
    public listExecutionArtifactsApiV1ExecutionRunsRunIdArtifactsGet({
        runId,
    }: {
        runId: string,
    }): CancelablePromise<Array<ArtifactResponse>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/execution/runs/{run_id}/artifacts',
            path: {
                'run_id': runId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Download Execution Artifact
     * @returns any Successful Response
     * @throws ApiError
     */
    public downloadExecutionArtifactApiV1ExecutionRunsRunIdArtifactsArtifactIdDownloadGet({
        runId,
        artifactId,
    }: {
        runId: string,
        artifactId: string,
    }): CancelablePromise<any> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/execution/runs/{run_id}/artifacts/{artifact_id}/download',
            path: {
                'run_id': runId,
                'artifact_id': artifactId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
