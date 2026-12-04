/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { DocumentCreate } from './DocumentCreate';
import type { PaymentStatus } from './PaymentStatus';
export type FinancialCreate = {
    accountant_notes?: (string | null);
    accountant_reviewed_at?: (string | null);
    bank_fee_amount?: (number | string);
    bank_fee_currency?: (string | null);
    bank_purpose_code?: (string | null);
    contract_reference?: (string | null);
    credit_date?: (string | null);
    direct_fees_inr?: (number | string | null);
    documents?: Array<DocumentCreate>;
    exchange_rate_date?: (string | null);
    exchange_rate_source?: (string | null);
    exchange_rate_to_inr?: (number | string | null);
    gross_amount: (number | string);
    inr_credited?: (number | string | null);
    inr_expected?: (number | string | null);
    invoice_date?: (string | null);
    invoice_reference?: (string | null);
    opportunity_id?: (string | null);
    original_currency: string;
    payer_country?: (string | null);
    payer_name: string;
    payment_status: PaymentStatus;
    platform_fee_amount?: (number | string);
    platform_fee_currency?: (string | null);
    platform_name?: (string | null);
    processing_fee_amount?: (number | string);
    processing_fee_currency?: (string | null);
    remittance_advice_reference?: (string | null);
    tax_provision_estimate_inr?: (number | string | null);
};

