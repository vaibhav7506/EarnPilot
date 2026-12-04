/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type ScoreResponse = {
    created_at: string;
    finished_at: (string | null);
    id: string;
    input_snapshot_hash: string;
    risk_flags: Array<string>;
    rubric_version: string;
    selected_model: (string | null);
    selected_provider: (string | null);
    status: string;
    uncertainty: (string | null);
    validated_output: (Record<string, any> | null);
};

