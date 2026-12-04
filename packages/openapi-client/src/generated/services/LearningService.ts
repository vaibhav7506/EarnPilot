/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { MonthlyLearningResponse } from '../models/MonthlyLearningResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class LearningService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Get Monthly Report
     * @returns MonthlyLearningResponse Successful Response
     * @throws ApiError
     */
    public getMonthlyLearningReport({
        month,
    }: {
        month: string,
    }): CancelablePromise<MonthlyLearningResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/learning/monthly/{month}',
            path: {
                'month': month,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
