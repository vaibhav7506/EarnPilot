/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type WeightProposalResponse = {
    approval_required: boolean;
    auto_apply: boolean;
    bounded_adjustments: Record<string, number>;
    current_weights: Record<string, number>;
    historical_simulation: Record<string, any>;
    overfitting_risk: WeightProposalResponse.overfitting_risk;
    proposal_hash: string;
    proposed_weights: Record<string, number>;
    rollback_path: string;
    sample_size: number;
    uncertainty: number;
};
export namespace WeightProposalResponse {
    export enum overfitting_risk {
        HIGH = 'high',
        MEDIUM = 'medium',
        LOW = 'low',
    }
}

