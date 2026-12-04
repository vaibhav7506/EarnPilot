/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { WebhookResponse } from '../models/WebhookResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class WebhooksService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Github Webhook
     * @returns WebhookResponse Successful Response
     * @throws ApiError
     */
    public receiveGithubOutcomeWebhook({
        xGitHubEvent,
        xGitHubDelivery,
        xHubSignature256,
    }: {
        xGitHubEvent: string,
        xGitHubDelivery: string,
        xHubSignature256: string,
    }): CancelablePromise<WebhookResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/webhooks/github',
            headers: {
                'X-GitHub-Event': xGitHubEvent,
                'X-GitHub-Delivery': xGitHubDelivery,
                'X-Hub-Signature-256': xHubSignature256,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
