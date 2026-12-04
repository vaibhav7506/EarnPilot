/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { RunnerBootstrapResponse } from '../models/RunnerBootstrapResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class RunnerService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Runner Bootstrap
     * @returns RunnerBootstrapResponse Successful Response
     * @throws ApiError
     */
    public runnerBootstrapApiV1RunnerBootstrapPost({
        authorization,
    }: {
        authorization: string,
    }): CancelablePromise<RunnerBootstrapResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/runner/bootstrap',
            headers: {
                'authorization': authorization,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
