/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { HealthResponse } from '../models/HealthResponse';
import type { ReadinessResponse } from '../models/ReadinessResponse';
import type { VersionResponse } from '../models/VersionResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class SystemService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Health
     * @returns HealthResponse Successful Response
     * @throws ApiError
     */
    public getHealth(): CancelablePromise<HealthResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/health',
        });
    }
    /**
     * Readiness
     * @returns ReadinessResponse Successful Response
     * @throws ApiError
     */
    public getReadiness(): CancelablePromise<ReadinessResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/ready',
        });
    }
    /**
     * Version
     * @returns VersionResponse Successful Response
     * @throws ApiError
     */
    public getVersion(): CancelablePromise<VersionResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/version',
        });
    }
}
