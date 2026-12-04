/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { DocumentResponse } from './DocumentResponse';
export type FinancialResponse = {
    accountant_notes: (string | null);
    accountant_reviewed_at: (string | null);
    bank_fee_amount: string;
    bank_fee_currency: (string | null);
    bank_purpose_code: (string | null);
    contract_reference: (string | null);
    credit_date: (string | null);
    direct_fees_inr: (string | null);
    documents?: Array<DocumentResponse>;
    exchange_rate_date: (string | null);
    exchange_rate_source: (string | null);
    exchange_rate_to_inr: (string | null);
    gross_amount: string;
    id: string;
    inr_credited: (string | null);
    inr_expected: (string | null);
    invoice_date: (string | null);
    invoice_reference: (string | null);
    opportunity_id: (string | null);
    original_currency: string;
    payer_country: (string | null);
    payer_name: string;
    payment_status: string;
    platform_fee_amount: string;
    platform_fee_currency: (string | null);
    platform_name: (string | null);
    processing_fee_amount: string;
    processing_fee_currency: (string | null);
    remittance_advice_reference: (string | null);
    replayed?: boolean;
    tax_provision_estimate_inr: (string | null);
    version: number;
};

