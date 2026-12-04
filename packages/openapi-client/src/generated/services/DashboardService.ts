/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { CostMonitor } from '../models/CostMonitor';
import type { DashboardOpportunityDetail } from '../models/DashboardOpportunityDetail';
import type { DashboardOpportunityPage } from '../models/DashboardOpportunityPage';
import type { DashboardOverview } from '../models/DashboardOverview';
import type { DashboardSettings } from '../models/DashboardSettings';
import type { DashboardSettingsUpdate } from '../models/DashboardSettingsUpdate';
import type { TriageResponse } from '../models/TriageResponse';
import type { TriageUpdate } from '../models/TriageUpdate';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class DashboardService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Cost Monitor
     * @returns CostMonitor Successful Response
     * @throws ApiError
     */
    public getDashboardCostMonitor(): CancelablePromise<CostMonitor> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/dashboard/costs',
        });
    }
    /**
     * Opportunities
     * @returns DashboardOpportunityPage Successful Response
     * @throws ApiError
     */
    public listDashboardOpportunities({
        q,
        state,
        triage,
        freshness,
        sort = 'updated',
        order = 'desc',
        cursor,
        limit = 25,
    }: {
        q?: (string | null),
        state?: (string | null),
        triage?: (string | null),
        freshness?: (string | null),
        sort?: string,
        order?: string,
        cursor?: (string | null),
        limit?: number,
    }): CancelablePromise<DashboardOpportunityPage> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/dashboard/opportunities',
            query: {
                'q': q,
                'state': state,
                'triage': triage,
                'freshness': freshness,
                'sort': sort,
                'order': order,
                'cursor': cursor,
                'limit': limit,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Opportunity Detail
     * @returns DashboardOpportunityDetail Successful Response
     * @throws ApiError
     */
    public getDashboardOpportunity({
        opportunityId,
    }: {
        opportunityId: string,
    }): CancelablePromise<DashboardOpportunityDetail> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/dashboard/opportunities/{opportunity_id}',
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
     * Update Triage
     * @returns TriageResponse Successful Response
     * @throws ApiError
     */
    public updateOpportunityTriage({
        opportunityId,
        idempotencyKey,
        requestBody,
    }: {
        opportunityId: string,
        idempotencyKey: string,
        requestBody: TriageUpdate,
    }): CancelablePromise<TriageResponse> {
        return this.httpRequest.request({
            method: 'PUT',
            url: '/api/v1/dashboard/opportunities/{opportunity_id}/triage',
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
     * Overview
     * @returns DashboardOverview Successful Response
     * @throws ApiError
     */
    public getDashboardOverview(): CancelablePromise<DashboardOverview> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/dashboard/overview',
        });
    }
    /**
     * Get Dashboard Settings
     * @returns DashboardSettings Successful Response
     * @throws ApiError
     */
    public getDashboardSettings(): CancelablePromise<DashboardSettings> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/dashboard/settings',
        });
    }
    /**
     * Update Dashboard Settings
     * @returns DashboardSettings Successful Response
     * @throws ApiError
     */
    public updateDashboardSettings({
        requestBody,
    }: {
        requestBody: DashboardSettingsUpdate,
    }): CancelablePromise<DashboardSettings> {
        return this.httpRequest.request({
            method: 'PUT',
            url: '/api/v1/dashboard/settings',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
