from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlparse, urlunparse
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import (
    AuditEvent,
    Job,
    JobStatus,
    Opportunity,
    OpportunitySourceSnapshot,
    OpportunityState,
    SourceAdapter,
)
from app.domain.jobs import complete_job, fail_job
from app.domain.state_machine import ALLOWED_TRANSITIONS, transition_opportunity
from app.sources.github import (
    DEFAULT_QUERY,
    GitHubIssuesClient,
    GitHubPage,
    GitHubProtocolError,
    GitHubRateLimitError,
    GitHubSourceError,
    RateLimit,
)
from app.sources.models import OpportunityIdentity, SourceHealth, SourcePollRun

ADAPTER_NAME = "github-bounty-search"
QUEUE_NAME = "source-polling"
JOB_TYPE = "github.poll_issues"
TITLE_PAYOUT = re.compile(
    r"^\[\s*(?P<amount>\d+(?:\.\d+)?)\s+(?P<currency>[A-Za-z][A-Za-z0-9._-]{1,11})\s*\]"
)


class DiscoveryConflictError(GitHubProtocolError):
    code = "github_duplicate_conflict"


@dataclass(frozen=True)
class NormalizedIssue:
    provider_id: str
    canonical_url: str
    organization: str
    repository: str
    issue_number: int
    title: str
    provider_state: str
    updated_at: datetime
    normalized_data: dict[str, Any]
    raw: dict[str, Any]

    @property
    def identities(self) -> tuple[tuple[str, str], ...]:
        return (
            ("provider_id", self.provider_id),
            ("canonical_url", self.canonical_url),
            (
                "repository_issue",
                f"{self.organization.lower()}/{self.repository.lower()}#{self.issue_number}",
            ),
        )


@dataclass(frozen=True)
class PollResult:
    poll_run_id: UUID
    pages: int
    items: int
    inserted: int
    updated: int
    stale: int
    snapshots: int


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _parse_datetime(value: object, field: str) -> datetime:
    if not isinstance(value, str):
        raise GitHubProtocolError(f"GitHub issue {field} is missing")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise GitHubProtocolError(f"GitHub issue {field} is invalid") from exc
    if parsed.tzinfo is None:
        raise GitHubProtocolError(f"GitHub issue {field} must include a timezone")
    return parsed


def _canonical_issue_url(value: object) -> tuple[str, str, str, int]:
    if not isinstance(value, str):
        raise GitHubProtocolError("GitHub issue html_url is missing")
    parsed = urlparse(value)
    pieces = [piece for piece in parsed.path.split("/") if piece]
    if parsed.scheme != "https" or parsed.netloc.lower() != "github.com" or len(pieces) != 4:
        raise GitHubProtocolError("GitHub issue canonical URL is invalid")
    organization, repository, issue_segment, number_value = pieces
    if issue_segment != "issues":
        raise GitHubProtocolError("GitHub search result is not an issue")
    try:
        number = int(number_value)
    except ValueError as exc:
        raise GitHubProtocolError("GitHub issue URL number is invalid") from exc
    canonical = urlunparse(
        ("https", "github.com", f"/{organization}/{repository}/issues/{number}", "", "", "")
    )
    return canonical, organization, repository, number


def _title_payout(title: str, canonical_url: str) -> dict[str, Any]:
    match = TITLE_PAYOUT.match(title)
    if match is None:
        return {
            "available": None,
            "amount": None,
            "currency": None,
            "verified": None,
            "evidence_url": None,
            "evidence_field": None,
            "payment_evidence": None,
            "method": None,
        }
    try:
        amount = Decimal(match.group("amount"))
    except InvalidOperation as exc:  # defensive: the regex only admits decimal digits
        raise GitHubProtocolError("GitHub issue title payout is invalid") from exc
    if amount <= 0:
        raise GitHubProtocolError("GitHub issue title payout must be positive")
    return {
        "available": True,
        "amount": format(amount.normalize(), "f"),
        "currency": match.group("currency").upper(),
        "verified": True,
        "evidence_url": canonical_url,
        "evidence_field": "title",
        "payment_evidence": None,
        "method": None,
    }


def normalize_issue(raw: object) -> NormalizedIssue:
    if not isinstance(raw, dict):
        raise GitHubProtocolError("GitHub issue item must be an object")
    if "pull_request" in raw:
        raise GitHubProtocolError("GitHub search unexpectedly returned a pull request")
    provider_id = raw.get("id")
    number = raw.get("number")
    title = raw.get("title")
    state = raw.get("state")
    repository_url = raw.get("repository_url")
    if not isinstance(provider_id, int) or provider_id <= 0:
        raise GitHubProtocolError("GitHub issue provider ID is invalid")
    if not isinstance(number, int) or number <= 0:
        raise GitHubProtocolError("GitHub issue number is invalid")
    if not isinstance(title, str) or not title.strip():
        raise GitHubProtocolError("GitHub issue title is invalid")
    if state not in {"open", "closed"}:
        raise GitHubProtocolError("GitHub issue state is invalid")
    if not isinstance(repository_url, str):
        raise GitHubProtocolError("GitHub repository URL is missing")

    canonical, organization, repository, url_number = _canonical_issue_url(raw.get("html_url"))
    expected_repository_url = f"https://api.github.com/repos/{organization}/{repository}"
    if repository_url.rstrip("/") != expected_repository_url or url_number != number:
        raise GitHubProtocolError("GitHub repository/issue identity is inconsistent")

    labels: list[str] = []
    for label in raw.get("labels") or []:
        if isinstance(label, str):
            labels.append(label)
        elif isinstance(label, dict) and isinstance(label.get("name"), str):
            labels.append(label["name"])
        else:
            raise GitHubProtocolError("GitHub issue label is malformed")
    assignees = raw.get("assignees") or []
    if not isinstance(assignees, list) or any(
        not isinstance(item, dict) or not isinstance(item.get("login"), str) for item in assignees
    ):
        raise GitHubProtocolError("GitHub issue assignees are malformed")

    updated_at = _parse_datetime(raw.get("updated_at"), "updated_at")
    normalized_data = {
        "provider": "github",
        "provider_state": state,
        "state_reason": raw.get("state_reason"),
        "issue_number": number,
        "api_url": raw.get("url"),
        "labels": labels,
        "assignees": [item["login"] for item in assignees],
        "body": raw.get("body") if isinstance(raw.get("body"), str) else None,
        "comments": raw.get("comments") if isinstance(raw.get("comments"), int) else None,
        "created_at": raw.get("created_at"),
        "updated_at": raw.get("updated_at"),
        "closed_at": raw.get("closed_at"),
        "locked": raw.get("locked") if isinstance(raw.get("locked"), bool) else None,
        "is_bounty_labelled": any(label.lower() == "bounty" for label in labels),
        "payout": _title_payout(title.strip(), canonical),
    }
    return NormalizedIssue(
        provider_id=str(provider_id),
        canonical_url=canonical,
        organization=organization,
        repository=repository,
        issue_number=number,
        title=title.strip(),
        provider_state=state,
        updated_at=updated_at,
        normalized_data=normalized_data,
        raw=raw,
    )


def _rate_limit_payload(rate_limit: RateLimit) -> dict[str, Any]:
    return {
        "limit": rate_limit.limit,
        "remaining": rate_limit.remaining,
        "reset_at": rate_limit.reset_at.isoformat() if rate_limit.reset_at else None,
        "resource": rate_limit.resource,
    }


def ensure_github_adapter(session: Session) -> SourceAdapter:
    adapter = session.scalar(select(SourceAdapter).where(SourceAdapter.name == ADAPTER_NAME))
    if adapter is None:
        adapter = SourceAdapter(
            name=ADAPTER_NAME,
            adapter_type="github_search_issues",
            enabled=True,
            public_config={
                "api_root": "https://api.github.com",
                "api_version": "2022-11-28",
                "query": DEFAULT_QUERY,
                "read_only": True,
            },
        )
        session.add(adapter)
        session.flush()
    health = session.get(SourceHealth, adapter.id)
    if health is None:
        session.add(
            SourceHealth(
                source_adapter_id=adapter.id,
                status="NEVER_RUN",
                consecutive_failures=0,
                updated_at=_utc_now(),
            )
        )
    return adapter


def _record_failure(
    session: Session,
    *,
    adapter_id: UUID,
    poll_run_id: UUID,
    error: GitHubSourceError,
    rate_limit: RateLimit,
) -> None:
    now = _utc_now()
    session.rollback()
    with session.begin():
        run = session.get(SourcePollRun, poll_run_id)
        health = session.get(SourceHealth, adapter_id)
        if run is not None:
            run.status = "FAILED"
            run.finished_at = now
            run.error_code = error.code
            run.error_message = str(error)[:2000]
            run.rate_limit = _rate_limit_payload(rate_limit)
        if health is not None:
            health.status = "DEGRADED"
            health.last_attempt_at = now
            health.last_failure_at = now
            health.consecutive_failures += 1
            health.last_error_code = error.code
            health.last_error_message = str(error)[:2000]
            health.rate_limit_remaining = rate_limit.remaining
            health.rate_limit_reset_at = rate_limit.reset_at
            health.updated_at = now


def _snapshot_hash(raw: dict[str, Any]) -> str:
    rendered = json.dumps(raw, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(rendered.encode()).hexdigest()


def _find_opportunity(
    session: Session, adapter_id: UUID, issue: NormalizedIssue
) -> Opportunity | None:
    keys = [key for _, key in issue.identities]
    identities = session.scalars(
        select(OpportunityIdentity).where(
            OpportunityIdentity.source_adapter_id == adapter_id,
            OpportunityIdentity.identity_key.in_(keys),
        )
    ).all()
    candidate_ids = {identity.opportunity_id for identity in identities}
    direct = session.scalars(
        select(Opportunity).where(
            or_(
                (Opportunity.source_adapter_id == adapter_id)
                & (Opportunity.external_id == issue.provider_id),
                Opportunity.canonical_url == issue.canonical_url,
                (Opportunity.organization == issue.organization)
                & (Opportunity.repository == issue.repository),
            )
        )
    ).all()
    for candidate in direct:
        same_repository_issue = (
            candidate.organization == issue.organization
            and candidate.repository == issue.repository
            and candidate.normalized_data.get("issue_number") == issue.issue_number
        )
        if (
            candidate.external_id == issue.provider_id
            or candidate.canonical_url == issue.canonical_url
            or same_repository_issue
        ):
            candidate_ids.add(candidate.id)
    if len(candidate_ids) > 1:
        raise DiscoveryConflictError("GitHub identities resolve to multiple opportunities")
    return session.get(Opportunity, next(iter(candidate_ids))) if candidate_ids else None


def _ensure_identities(
    session: Session, adapter_id: UUID, opportunity_id: UUID, issue: NormalizedIssue, now: datetime
) -> None:
    for identity_type, identity_key in issue.identities:
        identity = session.scalar(
            select(OpportunityIdentity).where(
                OpportunityIdentity.source_adapter_id == adapter_id,
                OpportunityIdentity.identity_type == identity_type,
                OpportunityIdentity.identity_key == identity_key,
            )
        )
        if identity is None:
            session.add(
                OpportunityIdentity(
                    opportunity_id=opportunity_id,
                    source_adapter_id=adapter_id,
                    identity_type=identity_type,
                    identity_key=identity_key,
                    created_at=now,
                )
            )
        elif identity.opportunity_id != opportunity_id:
            raise DiscoveryConflictError("GitHub identity is already owned by another opportunity")


def _transition_if_allowed(
    session: Session,
    opportunity: Opportunity,
    target: OpportunityState,
    issue: NormalizedIssue,
) -> bool:
    current = OpportunityState(opportunity.state)
    if current == target or target not in ALLOWED_TRANSITIONS[current]:
        return False
    transition_opportunity(
        session,
        opportunity_id=opportunity.id,
        target=target,
        expected_version=opportunity.version,
        idempotency_key=f"github:{issue.provider_id}:{issue.updated_at.isoformat()}:{target.value}",
        actor_type="source_adapter",
        actor_id=ADAPTER_NAME,
        request_id=f"poll:{issue.provider_id}",
        trace_id=f"poll:{issue.provider_id}",
        reason=f"GitHub issue observed as {issue.provider_state}",
    )
    return True


def _upsert_issue(
    session: Session, adapter: SourceAdapter, issue: NormalizedIssue, now: datetime
) -> tuple[bool, bool, bool, bool]:
    opportunity = _find_opportunity(session, adapter.id, issue)
    inserted = opportunity is None
    changed = False
    if opportunity is None:
        opportunity = Opportunity(
            source_adapter_id=adapter.id,
            external_id=issue.provider_id,
            title=issue.title,
            canonical_url=issue.canonical_url,
            organization=issue.organization,
            repository=issue.repository,
            state=OpportunityState.DISCOVERED.value,
            normalized_data=issue.normalized_data,
        )
        session.add(opportunity)
        session.flush()
        session.add(
            AuditEvent(
                opportunity_id=opportunity.id,
                sequence=1,
                scope=f"opportunity:{opportunity.id}:lifecycle",
                event_type="opportunity.discovered",
                actor_type="source_adapter",
                actor_id=ADAPTER_NAME,
                idempotency_key=f"github:{issue.provider_id}:discovered",
                from_state=None,
                to_state=OpportunityState.DISCOVERED.value,
                payload={"provider": "github"},
                request_id=f"poll:{issue.provider_id}",
                trace_id=f"poll:{issue.provider_id}",
            )
        )
        _transition_if_allowed(session, opportunity, OpportunityState.NORMALIZED, issue)
        changed = True
    else:
        new_values = {
            "source_adapter_id": adapter.id,
            "external_id": issue.provider_id,
            "title": issue.title,
            "canonical_url": issue.canonical_url,
            "organization": issue.organization,
            "repository": issue.repository,
            "normalized_data": issue.normalized_data,
        }
        changed = any(getattr(opportunity, key) != value for key, value in new_values.items())
        if changed:
            for key, value in new_values.items():
                setattr(opportunity, key, value)
            opportunity.version += 1

    _ensure_identities(session, adapter.id, opportunity.id, issue, now)
    content_hash = _snapshot_hash(issue.raw)
    snapshot = session.scalar(
        select(OpportunitySourceSnapshot).where(
            OpportunitySourceSnapshot.opportunity_id == opportunity.id,
            OpportunitySourceSnapshot.content_hash == content_hash,
        )
    )
    snapshot_inserted = snapshot is None
    if snapshot is None:
        session.add(
            OpportunitySourceSnapshot(
                opportunity_id=opportunity.id,
                source_url=issue.canonical_url,
                content_hash=content_hash,
                payload=issue.raw,
                captured_at=now,
            )
        )

    stale = issue.provider_state == "closed" or not issue.normalized_data["is_bounty_labelled"]
    transitioned_stale = False
    if stale:
        transitioned_stale = _transition_if_allowed(
            session, opportunity, OpportunityState.STALE, issue
        )
    elif opportunity.state in {OpportunityState.DISCOVERED.value, OpportunityState.STALE.value}:
        _transition_if_allowed(session, opportunity, OpportunityState.NORMALIZED, issue)
    return inserted, changed and not inserted, snapshot_inserted, transitioned_stale


def run_github_poll(
    session: Session,
    client: GitHubIssuesClient,
    *,
    job_id: UUID | None = None,
    per_page: int = 100,
    max_pages: int = 10,
) -> PollResult:
    now = _utc_now()
    with session.begin():
        adapter = ensure_github_adapter(session)
    adapter_id = adapter.id
    with session.begin():
        poll_run = SourcePollRun(
            source_adapter_id=adapter_id,
            job_id=job_id,
            status="RUNNING",
            started_at=now,
        )
        session.add(poll_run)
        session.flush()
        poll_run_id = poll_run.id

    pages: list[GitHubPage] = []
    try:
        pages = list(client.search_pages(per_page=per_page, max_pages=max_pages))
        issues_by_id: dict[str, NormalizedIssue] = {}
        for page in pages:
            for raw in page.payload["items"]:
                issue = normalize_issue(raw)
                existing = issues_by_id.get(issue.provider_id)
                if existing is not None and existing.raw != issue.raw:
                    raise DiscoveryConflictError(
                        "GitHub provider ID repeated with conflicting data"
                    )
                issues_by_id[issue.provider_id] = issue
        identity_owners: dict[tuple[str, str], str] = {}
        for issue in issues_by_id.values():
            for identity in issue.identities:
                owner = identity_owners.get(identity)
                if owner is not None and owner != issue.provider_id:
                    raise DiscoveryConflictError(
                        "GitHub response contains duplicate canonical issue identities"
                    )
                identity_owners[identity] = issue.provider_id

        existing_rows = session.scalars(
            select(Opportunity).where(Opportunity.source_adapter_id == adapter_id)
        ).all()
        unseen = [
            (row.organization, row.repository, row.normalized_data.get("issue_number"))
            for row in existing_rows
            if row.external_id not in issues_by_id
        ]
        session.rollback()
        for organization, repository, issue_number in unseen:
            if organization and repository and isinstance(issue_number, int):
                detail = client.get_issue(organization, repository, issue_number)
                pages.append(detail)
                normalized = normalize_issue(detail.payload)
                issues_by_id[normalized.provider_id] = normalized

        inserted = updated = stale = snapshots = 0
        applied_at = _utc_now()
        with session.begin():
            stored_adapter = session.get(SourceAdapter, adapter_id)
            run = session.get(SourcePollRun, poll_run_id)
            health = session.get(SourceHealth, adapter_id)
            if stored_adapter is None or run is None or health is None:
                raise RuntimeError("GitHub source records disappeared during polling")
            for issue in issues_by_id.values():
                was_inserted, was_updated, snapshot_inserted, became_stale = _upsert_issue(
                    session, stored_adapter, issue, applied_at
                )
                inserted += int(was_inserted)
                updated += int(was_updated)
                snapshots += int(snapshot_inserted)
                stale += int(became_stale)
            run.status = "SUCCEEDED"
            run.finished_at = applied_at
            run.page_count = len(pages)
            run.item_count = len(issues_by_id)
            run.inserted_count = inserted
            run.updated_count = updated
            run.stale_count = stale
            run.snapshot_count = snapshots
            run.rate_limit = _rate_limit_payload(client.last_rate_limit)
            health.status = "HEALTHY"
            health.last_attempt_at = applied_at
            health.last_success_at = applied_at
            health.consecutive_failures = 0
            health.last_error_code = None
            health.last_error_message = None
            health.rate_limit_remaining = client.last_rate_limit.remaining
            health.rate_limit_reset_at = client.last_rate_limit.reset_at
            health.updated_at = applied_at
        return PollResult(
            poll_run_id, len(pages), len(issues_by_id), inserted, updated, stale, snapshots
        )
    except GitHubSourceError as exc:
        _record_failure(
            session,
            adapter_id=adapter_id,
            poll_run_id=poll_run_id,
            error=exc,
            rate_limit=client.last_rate_limit,
        )
        raise


def schedule_github_poll(
    session: Session, *, scheduled_for: datetime | None = None, interval_minutes: int = 15
) -> Job:
    available_at = scheduled_for or _utc_now()
    bucket = int(available_at.timestamp()) // (interval_minutes * 60)
    idempotency_key = f"github-poll:{bucket}"
    existing = session.scalar(
        select(Job).where(Job.queue_name == QUEUE_NAME, Job.idempotency_key == idempotency_key)
    )
    if existing is not None:
        return existing
    job = Job(
        queue_name=QUEUE_NAME,
        job_type=JOB_TYPE,
        payload={"source": "github", "read_only": True},
        status=JobStatus.PENDING.value,
        idempotency_key=idempotency_key,
        max_attempts=5,
        available_at=available_at,
    )
    session.add(job)
    session.flush()
    return job


def execute_github_poll_job(
    session: Session, client: GitHubIssuesClient, *, job: Job, worker_id: str
) -> PollResult:
    if job.job_type != JOB_TYPE or job.payload.get("source") != "github":
        raise ValueError("job is not a GitHub polling job")
    try:
        result = run_github_poll(session, client, job_id=job.id)
    except GitHubRateLimitError as exc:
        with session.begin():
            fail_job(
                session,
                job_id=job.id,
                worker_id=worker_id,
                error=str(exc),
                retry_delay_seconds=max(1, int(exc.retry_after_seconds)),
            )
        raise
    except GitHubSourceError as exc:
        with session.begin():
            fail_job(
                session,
                job_id=job.id,
                worker_id=worker_id,
                error=str(exc),
                retry_delay_seconds=min(900, 30 * (2 ** max(0, job.attempts - 1))),
            )
        raise
    with session.begin():
        complete_job(session, job_id=job.id, worker_id=worker_id)
        schedule_github_poll(session, scheduled_for=_utc_now() + timedelta(minutes=15))
    return result
