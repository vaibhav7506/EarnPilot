/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ResearchTaskCreate } from '../models/ResearchTaskCreate';
import type { ResearchTaskCreated } from '../models/ResearchTaskCreated';
import type { ResearchTaskResponse } from '../models/ResearchTaskResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class ResearchService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Task
     * @returns ResearchTaskCreated Successful Response
     * @throws ApiError
     */
    public createResearchTask({
        idempotencyKey,
        requestBody,
    }: {
        idempotencyKey: string,
        requestBody: ResearchTaskCreate,
    }): CancelablePromise<ResearchTaskCreated> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/research/tasks',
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
     * Get Task
     * @returns ResearchTaskResponse Successful Response
     * @throws ApiError
     */
    public getResearchTask({
        taskId,
    }: {
        taskId: string,
    }): CancelablePromise<ResearchTaskResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/research/tasks/{task_id}',
            path: {
                'task_id': taskId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
