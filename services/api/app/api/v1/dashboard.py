from __future__ import annotations

import base64
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.v1.schemas import ErrorResponse
from app.core.admin_auth import AdminIdentity, require_admin
from app.core.errors import ConflictError, DomainError, NotFoundError
from app.core.logging import current_request_id, current_trace_id
from app.dashboard.models import OpportunityTriage
from app.db.models import (
    AuditEvent,
    EligibilityDecision,
    Opportunity,
    OpportunitySourceSnapshot,
    Scorecard,
    SourceAdapter,
    SystemSetting,
)
from app.db.session import get_session
from app.scoring.models import (
    EligibilityEvidence,
    EligibilityPolicy,
    LLMRequestLog,
    ScoringBudgetPolicy,
    ScoringRun,
)
from app.sources.discovery import ADAPTER_NAME
from app.sources.models import SourceHealth

router = APIRouter(prefix="/dashboard", tags=["dashboard"], dependencies=[Depends(require_admin)])


class DashboardOpportunity(BaseModel):
    id: UUID
    title: str
    organization: str | None
    repository: str | None
    canonical_url: str
    state: str
    version: int
    triage_status: str
    triage_version: int
    updated_at: datetime
    source_captured_at: datetime | None
    freshness: Literal["current", "stale", "unknown"]
    eligible: bool | None
    eligibility_reason: str | None
    total_score: Decimal | None
    uncertainty: Decimal | None
    estimated_hours_likely: Decimal | None
    estimated_value_amount: Decimal | None
    estimated_value_currency: str | None
    llm_cost_usd: Decimal


class DashboardOpportunityPage(BaseModel):
    items: list[DashboardOpportunity]
    next_cursor: str | None
    total: int


class DashboardOverview(BaseModel):
    total_opportunities: int
    eligible: int
    scored: int
    shortlisted: int
    rejected: int
    stale_or_unknown: int
    cost_today_usd: Decimal
    cost_month_usd: Decimal
    source_status: str
    source_last_success_at: datetime | None


class EvidenceRecord(BaseModel):
    id: UUID
    source_url: str
    content_hash: str
    captured_at: datetime
    freshness: str
    payload: dict[str, Any]


class EligibilityFactRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    reason_code: str
    fact_status: str
    evidence_path: str
    evidence_value: Any
    explanation: str


class DashboardOpportunityDetail(BaseModel):
    opportunity: DashboardOpportunity
    normalized_data: dict[str, Any]
    evidence: list[EvidenceRecord]
    eligibility_facts: list[EligibilityFactRecord]
    score: dict[str, Any] | None
    score_risk_flags: list[str]
    score_provider: str | None
    score_model: str | None
    request_costs: list[dict[str, Any]]


class CostMonitor(BaseModel):
    today_usd: Decimal
    month_usd: Decimal
    by_provider: dict[str, Decimal]
    attempts: list[dict[str, Any]]


class ProviderSetting(BaseModel):
    enabled: bool
    model: str
    credential_configured: bool


class DashboardSettings(BaseModel):
    configured: bool
    version: int
    skills: list[str]
    excluded_stacks: list[str]
    available_platforms: list[str]
    available_payout_methods: list[str]
    contribution_capabilities: list[str]
    minimum_verified_payout: Decimal | None
    payout_currency: str | None
    maximum_maintainer_inactivity_days: int | None
    per_call_usd: Decimal | None
    per_opportunity_usd: Decimal | None
    daily_usd: Decimal | None
    monthly_usd: Decimal | None
    max_retries_per_provider: int | None
    gemini: ProviderSetting
    groq: ProviderSetting


class DashboardSettingsUpdate(BaseModel):
    expected_version: int = Field(ge=0)
    skills: list[str] = Field(max_length=100)
    excluded_stacks: list[str] = Field(max_length=100)
    available_platforms: list[str] = Field(max_length=50)
    available_payout_methods: list[str] = Field(max_length=50)
    contribution_capabilities: list[str] = Field(max_length=100)
    minimum_verified_payout: Decimal = Field(ge=0)
    payout_currency: str = Field(pattern=r"^[A-Z]{3}$")
    maximum_maintainer_inactivity_days: int = Field(ge=1, le=3650)
    per_call_usd: Decimal = Field(gt=0)
    per_opportunity_usd: Decimal = Field(gt=0)
    daily_usd: Decimal = Field(gt=0)
    monthly_usd: Decimal = Field(gt=0)
    max_retries_per_provider: int = Field(ge=0, le=5)
    gemini_enabled: bool
    groq_enabled: bool


class TriageUpdate(BaseModel):
    status: Literal["NONE", "SHORTLISTED", "REJECTED"]
    expected_version: int = Field(ge=0)
    reason: str | None = Field(default=None, max_length=2000)


class TriageResponse(BaseModel):
    status: str
    version: int
    reason: str | None
    replayed: bool


def _freshness(
    captured_at: datetime | None, now: datetime
) -> Literal["current", "stale", "unknown"]:
    if captured_at is None:
        return "unknown"
    comparable = captured_at if captured_at.tzinfo else captured_at.replace(tzinfo=UTC)
    return "stale" if now - comparable > timedelta(hours=72) else "current"


def _latest(session: Session, model: type[Any], opportunity_id: UUID, timestamp: Any) -> Any:
    return session.scalar(
        select(model)
        .where(model.opportunity_id == opportunity_id)
        .order_by(timestamp.desc(), model.id.desc())
        .limit(1)
    )


def _dashboard_item(session: Session, item: Opportunity, now: datetime) -> DashboardOpportunity:
    triage = session.get(OpportunityTriage, item.id)
    snapshot = _latest(
        session, OpportunitySourceSnapshot, item.id, OpportunitySourceSnapshot.captured_at
    )
    decision = _latest(session, EligibilityDecision, item.id, EligibilityDecision.created_at)
    score = _latest(session, ScoringRun, item.id, ScoringRun.created_at)
    scorecard = session.get(Scorecard, score.scorecard_id) if score and score.scorecard_id else None
    cost = session.scalar(
        select(func.coalesce(func.sum(LLMRequestLog.estimated_cost_usd), 0)).where(
            LLMRequestLog.opportunity_id == item.id
        )
    )
    return DashboardOpportunity(
        id=item.id,
        title=item.title,
        organization=item.organization,
        repository=item.repository,
        canonical_url=item.canonical_url,
        state=item.state,
        version=item.version,
        triage_status=triage.status if triage else "NONE",
        triage_version=triage.version if triage else 0,
        updated_at=item.updated_at,
        source_captured_at=snapshot.captured_at if snapshot else None,
        freshness=_freshness(snapshot.captured_at if snapshot else None, now),
        eligible=decision.eligible if decision else None,
        eligibility_reason=decision.reason_code if decision else None,
        total_score=scorecard.total_score if scorecard else None,
        uncertainty=score.uncertainty if score else None,
        estimated_hours_likely=score.effort_hours_likely if score else None,
        estimated_value_amount=score.expected_value_amount if score else None,
        estimated_value_currency=score.expected_value_currency if score else None,
        llm_cost_usd=Decimal(cost or 0),
    )


def _decode_cursor(cursor: str | None) -> int:
    if not cursor:
        return 0
    try:
        return int(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode())
    except (ValueError, UnicodeDecodeError) as exc:
        raise DomainError("invalid_cursor", "cursor is not valid", 422) from exc


def _encode_cursor(offset: int) -> str:
    return base64.urlsafe_b64encode(str(offset).encode()).decode().rstrip("=")


@router.get("/overview", operation_id="get_dashboard_overview", response_model=DashboardOverview)
def overview(session: Annotated[Session, Depends(get_session)]) -> DashboardOverview:
    now = datetime.now(UTC)
    items = [_dashboard_item(session, item, now) for item in session.scalars(select(Opportunity))]
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month = day.replace(day=1)
    adapter = session.scalar(select(SourceAdapter).where(SourceAdapter.name == ADAPTER_NAME))
    health = session.get(SourceHealth, adapter.id) if adapter else None
    return DashboardOverview(
        total_opportunities=len(items),
        eligible=sum(x.eligible is True for x in items),
        scored=sum(x.total_score is not None for x in items),
        shortlisted=sum(x.triage_status == "SHORTLISTED" for x in items),
        rejected=sum(x.triage_status == "REJECTED" for x in items),
        stale_or_unknown=sum(x.freshness != "current" for x in items),
        cost_today_usd=Decimal(
            session.scalar(
                select(func.coalesce(func.sum(LLMRequestLog.estimated_cost_usd), 0)).where(
                    LLMRequestLog.requested_at >= day
                )
            )
            or 0
        ),
        cost_month_usd=Decimal(
            session.scalar(
                select(func.coalesce(func.sum(LLMRequestLog.estimated_cost_usd), 0)).where(
                    LLMRequestLog.requested_at >= month
                )
            )
            or 0
        ),
        source_status=health.status if health else "UNCONFIGURED",
        source_last_success_at=health.last_success_at if health else None,
    )


@router.get(
    "/opportunities",
    operation_id="list_dashboard_opportunities",
    response_model=DashboardOpportunityPage,
)
def opportunities(
    session: Annotated[Session, Depends(get_session)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    state: Annotated[str | None, Query(max_length=40)] = None,
    triage: Annotated[str | None, Query(max_length=40)] = None,
    freshness: Annotated[str | None, Query(pattern="^(current|stale|unknown)$")] = None,
    sort: Annotated[str, Query(pattern="^(updated|score|cost|effort)$")] = "updated",
    order: Annotated[str, Query(pattern="^(asc|desc)$")] = "desc",
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> DashboardOpportunityPage:
    now = datetime.now(UTC)
    statement = select(Opportunity)
    if q:
        pattern = f"%{q.strip()}%"
        statement = statement.where(
            or_(
                Opportunity.title.ilike(pattern),
                Opportunity.organization.ilike(pattern),
                Opportunity.repository.ilike(pattern),
            )
        )
    if state:
        statement = statement.where(Opportunity.state == state)
    enriched = [_dashboard_item(session, item, now) for item in session.scalars(statement)]
    if triage:
        enriched = [item for item in enriched if item.triage_status == triage]
    if freshness:
        enriched = [item for item in enriched if item.freshness == freshness]
    key = {
        "updated": lambda x: x.updated_at,
        "score": lambda x: x.total_score if x.total_score is not None else Decimal(-1),
        "cost": lambda x: x.llm_cost_usd,
        "effort": lambda x: (
            x.estimated_hours_likely if x.estimated_hours_likely is not None else Decimal("999999")
        ),
    }[sort]
    enriched.sort(key=key, reverse=order == "desc")
    offset = _decode_cursor(cursor)
    page = enriched[offset : offset + limit]
    next_cursor = _encode_cursor(offset + limit) if offset + limit < len(enriched) else None
    return DashboardOpportunityPage(items=page, next_cursor=next_cursor, total=len(enriched))


@router.get(
    "/opportunities/{opportunity_id}",
    operation_id="get_dashboard_opportunity",
    response_model=DashboardOpportunityDetail,
    responses={404: {"model": ErrorResponse}},
)
def opportunity_detail(
    opportunity_id: UUID, session: Annotated[Session, Depends(get_session)]
) -> DashboardOpportunityDetail:
    item = session.get(Opportunity, opportunity_id)
    if item is None:
        raise NotFoundError("opportunity")
    now = datetime.now(UTC)
    snapshots = list(
        session.scalars(
            select(OpportunitySourceSnapshot)
            .where(OpportunitySourceSnapshot.opportunity_id == opportunity_id)
            .order_by(OpportunitySourceSnapshot.captured_at.desc())
        )
    )
    decision = _latest(session, EligibilityDecision, opportunity_id, EligibilityDecision.created_at)
    facts = (
        list(
            session.scalars(
                select(EligibilityEvidence)
                .where(EligibilityEvidence.eligibility_decision_id == decision.id)
                .order_by(EligibilityEvidence.created_at)
            )
        )
        if decision
        else []
    )
    score = _latest(session, ScoringRun, opportunity_id, ScoringRun.created_at)
    costs = list(
        session.scalars(
            select(LLMRequestLog)
            .where(LLMRequestLog.opportunity_id == opportunity_id)
            .order_by(LLMRequestLog.requested_at.desc())
        )
    )
    return DashboardOpportunityDetail(
        opportunity=_dashboard_item(session, item, now),
        normalized_data=item.normalized_data,
        evidence=[
            EvidenceRecord(
                id=x.id,
                source_url=x.source_url,
                content_hash=x.content_hash,
                captured_at=x.captured_at,
                freshness=_freshness(x.captured_at, now),
                payload=x.payload,
            )
            for x in snapshots
        ],
        eligibility_facts=[EligibilityFactRecord.model_validate(x) for x in facts],
        score=score.validated_output if score else None,
        score_risk_flags=score.risk_flags if score else [],
        score_provider=score.selected_provider if score else None,
        score_model=score.selected_model if score else None,
        request_costs=[
            {
                "provider": x.provider,
                "model": x.model,
                "status": x.status,
                "cost_usd": str(x.estimated_cost_usd),
                "requested_at": x.requested_at.isoformat(),
            }
            for x in costs
        ],
    )


@router.get("/costs", operation_id="get_dashboard_cost_monitor", response_model=CostMonitor)
def cost_monitor(session: Annotated[Session, Depends(get_session)]) -> CostMonitor:
    now = datetime.now(UTC)
    day, month = (
        now.replace(hour=0, minute=0, second=0, microsecond=0),
        now.replace(day=1, hour=0, minute=0, second=0, microsecond=0),
    )
    logs = list(
        session.scalars(
            select(LLMRequestLog).order_by(LLMRequestLog.requested_at.desc()).limit(100)
        )
    )
    by_provider: dict[str, Decimal] = {}
    for log in logs:
        by_provider[log.provider] = (
            by_provider.get(log.provider, Decimal(0)) + log.estimated_cost_usd
        )

    def total(since: datetime) -> Decimal:
        return Decimal(
            session.scalar(
                select(func.coalesce(func.sum(LLMRequestLog.estimated_cost_usd), 0)).where(
                    LLMRequestLog.requested_at >= since
                )
            )
            or 0
        )

    return CostMonitor(
        today_usd=total(day),
        month_usd=total(month),
        by_provider=by_provider,
        attempts=[
            {
                "id": str(x.id),
                "opportunity_id": str(x.opportunity_id),
                "provider": x.provider,
                "model": x.model,
                "status": x.status,
                "input_tokens": x.input_tokens,
                "cached_input_tokens": x.cached_input_tokens,
                "output_tokens": x.output_tokens,
                "duration_ms": x.duration_ms,
                "cost_usd": str(x.estimated_cost_usd),
                "fallback_reason": x.fallback_reason,
                "requested_at": x.requested_at.isoformat(),
            }
            for x in logs
        ],
    )


def _provider(enabled: bool, model: str, env_name: str) -> ProviderSetting:
    return ProviderSetting(
        enabled=enabled, model=model, credential_configured=bool(os.environ.get(env_name))
    )


@router.get("/settings", operation_id="get_dashboard_settings", response_model=DashboardSettings)
def get_dashboard_settings(session: Annotated[Session, Depends(get_session)]) -> DashboardSettings:
    profile = session.get(SystemSetting, "phase8.admin_profile")
    eligibility = session.get(EligibilityPolicy, "default")
    budget = session.get(ScoringBudgetPolicy, "default")
    value = profile.value if profile else {}
    return DashboardSettings(
        configured=profile is not None and eligibility is not None and budget is not None,
        version=profile.version if profile else 0,
        skills=value.get("skills", []),
        excluded_stacks=eligibility.excluded_stacks if eligibility else [],
        available_platforms=eligibility.available_platforms if eligibility else [],
        available_payout_methods=eligibility.available_payout_methods if eligibility else [],
        contribution_capabilities=eligibility.contribution_capabilities if eligibility else [],
        minimum_verified_payout=eligibility.minimum_verified_payout if eligibility else None,
        payout_currency=eligibility.payout_currency if eligibility else None,
        maximum_maintainer_inactivity_days=eligibility.maximum_maintainer_inactivity_days
        if eligibility
        else None,
        per_call_usd=budget.per_call_usd if budget else None,
        per_opportunity_usd=budget.per_opportunity_usd if budget else None,
        daily_usd=budget.daily_usd if budget else None,
        monthly_usd=budget.monthly_usd if budget else None,
        max_retries_per_provider=budget.max_retries_per_provider if budget else None,
        gemini=_provider(value.get("gemini_enabled", True), "gemini-2.5-flash", "GEMINI_API_KEY"),
        groq=_provider(value.get("groq_enabled", True), "openai/gpt-oss-20b", "GROQ_API_KEY"),
    )


@router.put("/settings", operation_id="update_dashboard_settings", response_model=DashboardSettings)
def update_dashboard_settings(
    body: DashboardSettingsUpdate,
    identity: Annotated[AdminIdentity, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> DashboardSettings:
    with session.begin():
        profile = session.scalar(
            select(SystemSetting)
            .where(SystemSetting.key == "phase8.admin_profile")
            .with_for_update()
        )
        current = profile.version if profile else 0
        if current != body.expected_version:
            raise ConflictError(
                "version_conflict",
                "settings changed since they were loaded",
                expected_version=body.expected_version,
                current_version=current,
            )
        if profile is None:
            profile = SystemSetting(key="phase8.admin_profile", value={}, version=1)
            session.add(profile)
        else:
            profile.version += 1
        profile.value = {
            "skills": sorted(set(body.skills)),
            "gemini_enabled": body.gemini_enabled,
            "groq_enabled": body.groq_enabled,
            "updated_by_github_id": identity.github_user_id,
        }
        eligibility = session.get(EligibilityPolicy, "default") or EligibilityPolicy(key="default")
        eligibility.minimum_verified_payout, eligibility.payout_currency = (
            body.minimum_verified_payout,
            body.payout_currency,
        )
        eligibility.available_platforms, eligibility.available_payout_methods = (
            sorted(set(body.available_platforms)),
            sorted(set(body.available_payout_methods)),
        )
        eligibility.excluded_stacks, eligibility.contribution_capabilities = (
            sorted(set(body.excluded_stacks)),
            sorted(set(body.contribution_capabilities)),
        )
        eligibility.maximum_maintainer_inactivity_days = body.maximum_maintainer_inactivity_days
        eligibility.version = (
            eligibility.version + 1 if session.get(EligibilityPolicy, "default") else 1
        )
        session.add(eligibility)
        budget = session.get(ScoringBudgetPolicy, "default") or ScoringBudgetPolicy(key="default")
        budget.per_call_usd, budget.per_opportunity_usd, budget.daily_usd, budget.monthly_usd = (
            body.per_call_usd,
            body.per_opportunity_usd,
            body.daily_usd,
            body.monthly_usd,
        )
        budget.max_retries_per_provider = body.max_retries_per_provider
        session.add(budget)
    return get_dashboard_settings(session)


@router.put(
    "/opportunities/{opportunity_id}/triage",
    operation_id="update_opportunity_triage",
    response_model=TriageResponse,
)
def update_triage(
    opportunity_id: UUID,
    body: TriageUpdate,
    identity: Annotated[AdminIdentity, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=255)],
) -> TriageResponse:
    scope = f"opportunity:{opportunity_id}:triage"
    with session.begin():
        opportunity = session.scalar(
            select(Opportunity).where(Opportunity.id == opportunity_id).with_for_update()
        )
        if opportunity is None:
            raise NotFoundError("opportunity")
        replay = session.scalar(
            select(AuditEvent).where(
                AuditEvent.scope == scope, AuditEvent.idempotency_key == idempotency_key
            )
        )
        triage = session.get(OpportunityTriage, opportunity_id)
        if replay:
            return TriageResponse(
                status=replay.payload["to"],
                version=replay.payload["version"],
                reason=replay.payload.get("reason"),
                replayed=True,
            )
        current_version = triage.version if triage else 0
        if current_version != body.expected_version:
            raise ConflictError(
                "version_conflict",
                "triage changed since it was loaded",
                expected_version=body.expected_version,
                current_version=current_version,
            )
        previous = triage.status if triage else "NONE"
        if triage is None:
            triage = OpportunityTriage(
                opportunity_id=opportunity_id,
                status=body.status,
                reason=body.reason,
                version=1,
                updated_by_github_id=identity.github_user_id,
            )
            session.add(triage)
        else:
            triage.status, triage.reason, triage.version, triage.updated_by_github_id = (
                body.status,
                body.reason,
                triage.version + 1,
                identity.github_user_id,
            )
        sequence = (
            int(
                session.scalar(
                    select(func.coalesce(func.max(AuditEvent.sequence), 0)).where(
                        AuditEvent.opportunity_id == opportunity_id
                    )
                )
                or 0
            )
            + 1
        )
        event = AuditEvent(
            opportunity_id=opportunity_id,
            sequence=sequence,
            scope=scope,
            event_type="opportunity.triage_changed",
            actor_type="human",
            actor_id=str(identity.github_user_id),
            idempotency_key=idempotency_key,
            from_state=None,
            to_state=None,
            payload={
                "from": previous,
                "to": body.status,
                "version": triage.version,
                "reason": body.reason,
            },
            request_id=current_request_id(),
            trace_id=current_trace_id(),
        )
        session.add(event)
    return TriageResponse(
        status=triage.status, version=triage.version, reason=triage.reason, replayed=False
    )
