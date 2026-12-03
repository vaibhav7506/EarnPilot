/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { BaseHttpRequest } from './core/BaseHttpRequest';
import type { OpenAPIConfig } from './core/OpenAPI';
import { FetchHttpRequest } from './core/FetchHttpRequest';
import { ApprovalsService } from './services/ApprovalsService';
import { DashboardService } from './services/DashboardService';
import { ExecutionService } from './services/ExecutionService';
import { FinanceService } from './services/FinanceService';
import { LearningService } from './services/LearningService';
import { OpportunitiesService } from './services/OpportunitiesService';
import { ResearchService } from './services/ResearchService';
import { RunnerService } from './services/RunnerService';
import { ScoringService } from './services/ScoringService';
import { SourcesService } from './services/SourcesService';
import { SystemService } from './services/SystemService';
import { WebhooksService } from './services/WebhooksService';
type HttpRequestConstructor = new (config: OpenAPIConfig) => BaseHttpRequest;
export class EarnPilotApiClient {
    public readonly approvals: ApprovalsService;
    public readonly dashboard: DashboardService;
    public readonly execution: ExecutionService;
    public readonly finance: FinanceService;
    public readonly learning: LearningService;
    public readonly opportunities: OpportunitiesService;
    public readonly research: ResearchService;
    public readonly runner: RunnerService;
    public readonly scoring: ScoringService;
    public readonly sources: SourcesService;
    public readonly system: SystemService;
    public readonly webhooks: WebhooksService;
    public readonly request: BaseHttpRequest;
    constructor(config?: Partial<OpenAPIConfig>, HttpRequest: HttpRequestConstructor = FetchHttpRequest) {
        this.request = new HttpRequest({
            BASE: config?.BASE ?? '',
            VERSION: config?.VERSION ?? '0.1.0',
            WITH_CREDENTIALS: config?.WITH_CREDENTIALS ?? false,
            CREDENTIALS: config?.CREDENTIALS ?? 'include',
            TOKEN: config?.TOKEN,
            USERNAME: config?.USERNAME,
            PASSWORD: config?.PASSWORD,
            HEADERS: config?.HEADERS,
            ENCODE_PATH: config?.ENCODE_PATH,
        });
        this.approvals = new ApprovalsService(this.request);
        this.dashboard = new DashboardService(this.request);
        this.execution = new ExecutionService(this.request);
        this.finance = new FinanceService(this.request);
        this.learning = new LearningService(this.request);
        this.opportunities = new OpportunitiesService(this.request);
        this.research = new ResearchService(this.request);
        this.runner = new RunnerService(this.request);
        this.scoring = new ScoringService(this.request);
        this.sources = new SourcesService(this.request);
        this.system = new SystemService(this.request);
        this.webhooks = new WebhooksService(this.request);
    }
}

