/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { FinancePolicyResponse } from '../models/FinancePolicyResponse';
import type { FinancePolicyUpdate } from '../models/FinancePolicyUpdate';
import type { FinancialCreate } from '../models/FinancialCreate';
import type { FinancialResponse } from '../models/FinancialResponse';
import type { MonthlyAnalyticsResponse } from '../models/MonthlyAnalyticsResponse';
import type { OutcomeCreate } from '../models/OutcomeCreate';
import type { OutcomeResponse } from '../models/OutcomeResponse';
import type { ReminderResponse } from '../models/ReminderResponse';
import type { ReminderUpdate } from '../models/ReminderUpdate';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class FinanceService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Export Csv
     * @returns any Successful Response
     * @throws ApiError
     */
    public exportAccountantCsv({
        month,
    }: {
        month: string,
    }): CancelablePromise<any> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/finance/accountant-export/{month}.csv',
            path: {
                'month': month,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Analytics
     * @returns MonthlyAnalyticsResponse Successful Response
     * @throws ApiError
     */
    public getMonthlyFinanceAnalytics({
        month,
    }: {
        month: string,
    }): CancelablePromise<MonthlyAnalyticsResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/finance/analytics/{month}',
            path: {
                'month': month,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Outcomes
     * @returns OutcomeResponse Successful Response
     * @throws ApiError
     */
    public listFinanceOutcomes({
        opportunityId,
    }: {
        opportunityId: string,
    }): CancelablePromise<Array<OutcomeResponse>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/finance/opportunities/{opportunity_id}/outcomes',
            path: {
                'opportunity_id': opportunityId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Outcome
     * @returns OutcomeResponse Successful Response
     * @throws ApiError
     */
    public recordFinanceOutcome({
        opportunityId,
        idempotencyKey,
        requestBody,
    }: {
        opportunityId: string,
        idempotencyKey: string,
        requestBody: OutcomeCreate,
    }): CancelablePromise<OutcomeResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/finance/opportunities/{opportunity_id}/outcomes',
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
     * Get Policy
     * @returns FinancePolicyResponse Successful Response
     * @throws ApiError
     */
    public getFinancePolicy(): CancelablePromise<FinancePolicyResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/finance/policy',
        });
    }
    /**
     * Put Policy
     * @returns FinancePolicyResponse Successful Response
     * @throws ApiError
     */
    public updateFinancePolicy({
        requestBody,
    }: {
        requestBody: FinancePolicyUpdate,
    }): CancelablePromise<FinancePolicyResponse> {
        return this.httpRequest.request({
            method: 'PUT',
            url: '/api/v1/finance/policy',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Financial Records
     * @returns FinancialResponse Successful Response
     * @throws ApiError
     */
    public listFinancialRecords({
        limit = 100,
    }: {
        limit?: number,
    }): CancelablePromise<Array<FinancialResponse>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/finance/records',
            query: {
                'limit': limit,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Financial Record
     * @returns FinancialResponse Successful Response
     * @throws ApiError
     */
    public createFinancialRecord({
        idempotencyKey,
        requestBody,
    }: {
        idempotencyKey: string,
        requestBody: FinancialCreate,
    }): CancelablePromise<FinancialResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/finance/records',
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
     * Reminders
     * @returns ReminderResponse Successful Response
     * @throws ApiError
     */
    public listComplianceReminders(): CancelablePromise<Array<ReminderResponse>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/finance/reminders',
        });
    }
    /**
     * Put Reminder
     * @returns ReminderResponse Successful Response
     * @throws ApiError
     */
    public updateComplianceReminder({
        reminderId,
        requestBody,
    }: {
        reminderId: string,
        requestBody: ReminderUpdate,
    }): CancelablePromise<ReminderResponse> {
        return this.httpRequest.request({
            method: 'PUT',
            url: '/api/v1/finance/reminders/{reminder_id}',
            path: {
                'reminder_id': reminderId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
