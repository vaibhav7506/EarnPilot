/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type TriageUpdate = {
    expected_version: number;
    reason?: (string | null);
    status: TriageUpdate.status;
};
export namespace TriageUpdate {
    export enum status {
        NONE = 'NONE',
        SHORTLISTED = 'SHORTLISTED',
        REJECTED = 'REJECTED',
    }
}

