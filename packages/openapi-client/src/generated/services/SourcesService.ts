/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { SourceStatusResponse } from '../models/SourceStatusResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class SourcesService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Github Source Status
     * @returns SourceStatusResponse Successful Response
     * @throws ApiError
     */
    public getGithubSourceStatus(): CancelablePromise<SourceStatusResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/sources/github/status',
            errors: {
                404: `Not Found`,
            },
        });
    }
}
