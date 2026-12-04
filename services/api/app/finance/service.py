from __future__ import annotations

import csv
import hashlib
import io
import json
from calendar import monthrange
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.core.logging import current_request_id, current_trace_id
from app.db.models import (
    AuditEvent,
    ComplianceReminder,
    CostLog,
    FinancePolicy,
    FinancialRecord,
    HumanTimeLog,
    Opportunity,
    OpportunityState,
    Outcome,
    OutcomeObservation,
    SupportingDocument,
)
from app.domain.state_machine import ALLOWED_TRANSITIONS, transition_opportunity


class OutcomeType(StrEnum):
    SUBMISSION = "SUBMISSION"
    RESPONSE = "RESPONSE"
    REVISION = "REVISION"
    ACCEPTANCE = "ACCEPTANCE"
    MERGE = "MERGE"
    REJECTION = "REJECTION"
    PAYMENT = "PAYMENT"
    UNPAID_CLOSURE = "UNPAID_CLOSURE"
    ABANDONMENT = "ABANDONMENT"


class PaymentStatus(StrEnum):
    PENDING = "PENDING"
    PARTIALLY_PAID = "PARTIALLY_PAID"
    PAID = "PAID"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"
    CLOSED_UNPAID = "CLOSED_UNPAID"


class ReviewStatus(StrEnum):
    UNREVIEWED = "unreviewed"
    REVIEW_REQUESTED = "review requested"
    CA_CONFIRMED = "CA confirmed"
    NOT_APPLICABLE = "not applicable per recorded advice"


REMINDER_CATEGORIES = (
    "invoice completeness",
    "payment evidence",
    "foreign-currency conversion records",
    "annual turnover review",
    "GST/LUT review where a CA says applicable",
    "export-proceeds documentation",
    "quarterly/annual accountant review",
)
DEFAULT_REMINDER_DAYS = {
    "invoice completeness": 0,
    "payment evidence": 0,
    "foreign-currency conversion records": 0,
    "annual turnover review": 365,
    "GST/LUT review where a CA says applicable": 90,
    "export-proceeds documentation": 30,
    "quarterly/annual accountant review": 90,
}


def canonical_sha256(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def ensure_finance_policy(session: Session) -> FinancePolicy:
    policy = session.get(FinancePolicy, "default")
    if policy is None:
        policy = FinancePolicy(
            key="default",
            tax_provision_percent=None,
            monthly_allocated_infra_inr=0,
            reminder_configuration=DEFAULT_REMINDER_DAYS,
            advice_status=ReviewStatus.UNREVIEWED.value,
            version=1,
        )
        session.add(policy)
        session.flush()
    return policy


def _target(outcome_type: OutcomeType) -> OpportunityState:
    return {
        OutcomeType.SUBMISSION: OpportunityState.SUBMITTED,
        OutcomeType.RESPONSE: OpportunityState.UNDER_REVIEW,
        OutcomeType.REVISION: OpportunityState.UNDER_REVIEW,
        OutcomeType.ACCEPTANCE: OpportunityState.ACCEPTED,
        OutcomeType.MERGE: OpportunityState.MERGED,
        OutcomeType.REJECTION: OpportunityState.CLOSED_UNPAID,
        OutcomeType.PAYMENT: OpportunityState.PAID,
        OutcomeType.UNPAID_CLOSURE: OpportunityState.CLOSED_UNPAID,
        OutcomeType.ABANDONMENT: OpportunityState.ABANDONED,
    }[outcome_type]


def _transition_path(current: OpportunityState, target: OpportunityState) -> list[OpportunityState]:
    if current == target:
        return []
    if target in ALLOWED_TRANSITIONS[current]:
        return [target]
    if target in {OpportunityState.MERGED, OpportunityState.PAID} and current in {
        OpportunityState.SUBMITTED,
        OpportunityState.UNDER_REVIEW,
    }:
        tail = (
            OpportunityState.MERGED if target is OpportunityState.MERGED else OpportunityState.PAID
        )
        return [OpportunityState.ACCEPTED, tail]
    return []


def record_outcome(
    session: Session,
    *,
    opportunity_id: UUID,
    outcome_type: OutcomeType,
    occurred_at: datetime,
    source: str,
    provider: str | None,
    provider_event_id: str | None,
    idempotency_key: str,
    external_reference: str | None,
    evidence_sha256: str | None,
    facts: dict[str, Any],
    actor_type: str,
    actor_id: str,
) -> tuple[OutcomeObservation, bool]:
    payload_sha = canonical_sha256(
        {
            "opportunity_id": str(opportunity_id),
            "outcome_type": outcome_type.value,
            "occurred_at": occurred_at.isoformat(),
            "source": source,
            "provider": provider,
            "provider_event_id": provider_event_id,
            "external_reference": external_reference,
            "evidence_sha256": evidence_sha256,
            "facts": facts,
        }
    )
    existing = session.scalar(
        select(OutcomeObservation).where(OutcomeObservation.idempotency_key == idempotency_key)
    )
    if existing is not None:
        if existing.payload_sha256 != payload_sha:
            raise ConflictError(
                "idempotency_key_reused",
                "idempotency key was already used for a different outcome",
            )
        return existing, True
    opportunity = session.scalar(
        select(Opportunity).where(Opportunity.id == opportunity_id).with_for_update()
    )
    if opportunity is None:
        raise NotFoundError("opportunity")
    amount = facts.get("payout_amount")
    currency = facts.get("payout_currency")
    outcome = Outcome(
        opportunity_id=opportunity.id,
        outcome_type=outcome_type.value,
        occurred_at=occurred_at,
        payout_amount=Decimal(str(amount)) if amount is not None else None,
        payout_currency=str(currency).upper() if currency else None,
        evidence_url=external_reference,
    )
    session.add(outcome)
    session.flush()
    observation = OutcomeObservation(
        outcome_id=outcome.id,
        opportunity_id=opportunity.id,
        source=source,
        provider=provider,
        provider_event_id=provider_event_id,
        idempotency_key=idempotency_key,
        external_reference=external_reference,
        evidence_sha256=evidence_sha256,
        payload_sha256=payload_sha,
        facts=facts,
        occurred_at=occurred_at,
    )
    session.add(observation)
    path = _transition_path(OpportunityState(opportunity.state), _target(outcome_type))
    for index, target in enumerate(path):
        transition_opportunity(
            session,
            opportunity_id=opportunity.id,
            target=target,
            expected_version=opportunity.version,
            idempotency_key=f"{idempotency_key}:state:{index}",
            actor_type=actor_type,
            actor_id=actor_id,
            request_id=current_request_id(),
            trace_id=current_trace_id(),
            reason=f"Phase 11 factual outcome: {outcome_type.value}",
        )
    if not path:
        sequence = session.scalar(
            select(func.coalesce(func.max(AuditEvent.sequence), 0)).where(
                AuditEvent.opportunity_id == opportunity.id
            )
        )
        session.add(
            AuditEvent(
                opportunity_id=opportunity.id,
                sequence=int(sequence or 0) + 1,
                scope=f"opportunity:{opportunity.id}:outcomes",
                event_type="outcome.observed",
                actor_type=actor_type,
                actor_id=actor_id,
                idempotency_key=idempotency_key,
                from_state=opportunity.state,
                to_state=opportunity.state,
                payload={"outcome_type": outcome_type.value, "payload_sha256": payload_sha},
                request_id=current_request_id(),
                trace_id=current_trace_id(),
            )
        )
    session.flush()
    return observation, False


def validate_financial_record(
    *,
    original_currency: str,
    payment_status: PaymentStatus,
    exchange_rate_to_inr: Decimal | None,
    exchange_rate_source: str | None,
    exchange_rate_date: datetime | None,
    inr_credited: Decimal | None,
    credit_date: datetime | None,
    documents: list[dict[str, Any]],
) -> None:
    if payment_status in {PaymentStatus.PAID, PaymentStatus.PARTIALLY_PAID}:
        if inr_credited is None or credit_date is None:
            raise ConflictError(
                "paid_credit_evidence_incomplete",
                "paid records require INR credited and credit date",
            )
        if original_currency.upper() != "INR" and (
            exchange_rate_to_inr is None
            or not exchange_rate_source
            or exchange_rate_date is None
            or not documents
        ):
            raise ConflictError(
                "foreign_payment_evidence_incomplete",
                "foreign paid records require FX source/date/rate and supporting evidence",
            )


def add_financial_record(
    session: Session,
    *,
    values: dict[str, Any],
    documents: list[dict[str, Any]],
    idempotency_key: str,
    actor_type: str,
    actor_id: str,
) -> tuple[FinancialRecord, bool]:
    request_sha = canonical_sha256(
        {
            "values": values,
            "documents": sorted(documents, key=canonical_sha256),
        }
    )
    existing = session.scalar(
        select(FinancialRecord).where(FinancialRecord.idempotency_key == idempotency_key)
    )
    if existing is not None:
        creation_event = session.scalar(
            select(AuditEvent).where(
                AuditEvent.event_type == "financial_record.created",
                AuditEvent.idempotency_key == idempotency_key,
            )
        )
        recorded_sha = (
            creation_event.payload.get("request_sha256") if creation_event is not None else None
        )
        if recorded_sha is not None and recorded_sha != request_sha:
            raise ConflictError(
                "idempotency_key_reused",
                "idempotency key was already used for a different financial record",
            )
        return existing, True
    status = PaymentStatus(values["payment_status"])
    validate_financial_record(
        original_currency=values["original_currency"],
        payment_status=status,
        exchange_rate_to_inr=values.get("exchange_rate_to_inr"),
        exchange_rate_source=values.get("exchange_rate_source"),
        exchange_rate_date=values.get("exchange_rate_date"),
        inr_credited=values.get("inr_credited"),
        credit_date=values.get("credit_date"),
        documents=documents,
    )
    record = FinancialRecord(idempotency_key=idempotency_key, **values)
    session.add(record)
    session.flush()
    for document in documents:
        session.add(SupportingDocument(financial_record_id=record.id, **document))
    sequence = session.scalar(
        select(func.coalesce(func.max(AuditEvent.sequence), 0)).where(
            AuditEvent.opportunity_id == record.opportunity_id
        )
    )
    session.add(
        AuditEvent(
            opportunity_id=record.opportunity_id,
            sequence=int(sequence or 0) + 1,
            scope=f"financial-record:{record.id}",
            event_type="financial_record.created",
            actor_type=actor_type,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload={
                "financial_record_id": str(record.id),
                "payment_status": record.payment_status,
                "document_hashes": sorted(item["sha256"] for item in documents),
                "request_sha256": request_sha,
            },
            request_id=current_request_id(),
            trace_id=current_trace_id(),
        )
    )
    policy = ensure_finance_policy(session)
    anchor = record.credit_date or record.invoice_date or datetime.now(UTC)
    for category in REMINDER_CATEGORIES:
        if category == "foreign-currency conversion records" and record.original_currency == "INR":
            continue
        days = policy.reminder_configuration.get(category)
        if not isinstance(days, int) or days < 0:
            continue
        session.add(
            ComplianceReminder(
                opportunity_id=record.opportunity_id,
                financial_record_id=record.id,
                category=category,
                due_at=anchor + timedelta(days=days),
                review_status=ReviewStatus.UNREVIEWED.value,
                configuration_snapshot={
                    "policy_key": policy.key,
                    "policy_version": policy.version,
                    "days": days,
                    "legal_determination": False,
                },
                idempotency_key=f"financial:{record.id}:{category}",
            )
        )
    session.flush()
    return record, False


def month_bounds(month: str) -> tuple[datetime, datetime]:
    try:
        year, number = (int(part) for part in month.split("-", maxsplit=1))
        start = datetime(year, number, 1, tzinfo=UTC)
    except (TypeError, ValueError) as exc:
        raise ValueError("month must use YYYY-MM") from exc
    days = monthrange(year, number)[1]
    return start, start + timedelta(days=days)


def monthly_analytics(session: Session, month: str) -> dict[str, Any]:
    start, end = month_bounds(month)
    records = session.scalars(
        select(FinancialRecord).where(
            func.coalesce(FinancialRecord.credit_date, FinancialRecord.invoice_date) >= start,
            func.coalesce(FinancialRecord.credit_date, FinancialRecord.invoice_date) < end,
        )
    ).all()
    confirmed = sum(
        (record.inr_credited or Decimal(0))
        for record in records
        if record.payment_status in {PaymentStatus.PAID.value, PaymentStatus.PARTIALLY_PAID.value}
    )
    pending = sum(
        (record.inr_expected or Decimal(0))
        for record in records
        if record.payment_status == PaymentStatus.PENDING.value
    )
    pending_unknown = sum(
        record.payment_status == PaymentStatus.PENDING.value and record.inr_expected is None
        for record in records
    )
    record_fees = sum((record.direct_fees_inr or Decimal(0)) for record in records)
    logged_costs = Decimal(
        session.scalar(
            select(func.coalesce(func.sum(CostLog.amount), 0)).where(
                CostLog.incurred_at >= start,
                CostLog.incurred_at < end,
                CostLog.currency == "INR",
            )
        )
        or 0
    )
    unconverted_costs = int(
        session.scalar(
            select(func.count())
            .select_from(CostLog)
            .where(
                CostLog.incurred_at >= start,
                CostLog.incurred_at < end,
                CostLog.currency != "INR",
            )
        )
        or 0
    )
    minutes = int(
        session.scalar(
            select(func.coalesce(func.sum(HumanTimeLog.minutes), 0)).where(
                HumanTimeLog.occurred_at >= start, HumanTimeLog.occurred_at < end
            )
        )
        or 0
    )
    policy = ensure_finance_policy(session)
    explicit_tax = sum((record.tax_provision_estimate_inr or Decimal(0)) for record in records)
    configured_tax = (
        confirmed * policy.tax_provision_percent / Decimal(100)
        if policy.tax_provision_percent is not None
        else explicit_tax
    )
    allocated = policy.monthly_allocated_infra_inr
    direct_costs = record_fees + logged_costs
    net = confirmed - direct_costs - allocated - configured_tax
    hours = Decimal(minutes) / Decimal(60)
    paid_opportunities = {
        record.opportunity_id
        for record in records
        if record.opportunity_id
        and record.payment_status in {PaymentStatus.PAID.value, PaymentStatus.PARTIALLY_PAID.value}
    }
    submitted = int(
        session.scalar(
            select(func.count(func.distinct(Outcome.opportunity_id))).where(
                Outcome.outcome_type == OutcomeType.SUBMISSION.value,
                Outcome.occurred_at >= start,
                Outcome.occurred_at < end,
            )
        )
        or 0
    )
    return {
        "month": month,
        "confirmed_revenue_inr": confirmed,
        "pending_revenue_inr": pending,
        "pending_revenue_unknown_count": pending_unknown,
        "direct_costs_inr": direct_costs,
        "allocated_infra_inr": allocated,
        "tax_provision_estimate_inr": configured_tax,
        "tax_provision_basis": (
            "configured budgeting percentage; not tax liability"
            if policy.tax_provision_percent is not None
            else "recorded estimates; not tax liability"
        ),
        "net_profit_estimate_inr": net,
        "human_hours": hours,
        "effective_hourly_rate_inr": net / hours if hours else None,
        "submitted_opportunities": submitted,
        "paid_opportunities": len(paid_opportunities),
        "submission_to_paid_rate": (
            Decimal(len(paid_opportunities)) / Decimal(submitted) if submitted else None
        ),
        "cost_per_paid_opportunity_inr": (
            (direct_costs + allocated) / Decimal(len(paid_opportunities))
            if paid_opportunities
            else None
        ),
        "unconverted_cost_count": unconverted_costs,
        "legal_determination": False,
    }


def accountant_csv(session: Session, month: str) -> str:
    start, end = month_bounds(month)
    records = session.scalars(
        select(FinancialRecord)
        .where(
            func.coalesce(FinancialRecord.credit_date, FinancialRecord.invoice_date) >= start,
            func.coalesce(FinancialRecord.credit_date, FinancialRecord.invoice_date) < end,
        )
        .order_by(FinancialRecord.credit_date, FinancialRecord.invoice_date, FinancialRecord.id)
    ).all()
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(
        [
            "invoice_reference",
            "invoice_date",
            "payer_name",
            "platform_name",
            "payer_country",
            "opportunity_id",
            "contract_reference",
            "gross_amount",
            "original_currency",
            "exchange_rate_to_inr",
            "exchange_rate_source",
            "exchange_rate_date",
            "inr_credited",
            "credit_date",
            "payment_status",
            "direct_fees_inr",
            "tax_provision_estimate_inr",
            "remittance_advice_reference",
            "bank_purpose_code",
            "accountant_notes",
            "supporting_document_hashes",
        ]
    )
    for record in records:
        hashes = session.scalars(
            select(SupportingDocument.sha256)
            .where(SupportingDocument.financial_record_id == record.id)
            .order_by(SupportingDocument.sha256)
        ).all()
        writer.writerow(
            [
                record.invoice_reference or "unknown",
                record.invoice_date.isoformat() if record.invoice_date else "unknown",
                record.payer_name,
                record.platform_name or "unknown",
                record.payer_country or "unknown",
                str(record.opportunity_id) if record.opportunity_id else "unknown",
                record.contract_reference or "unknown",
                record.gross_amount,
                record.original_currency,
                record.exchange_rate_to_inr or "unknown",
                record.exchange_rate_source or "unknown",
                record.exchange_rate_date.isoformat() if record.exchange_rate_date else "unknown",
                record.inr_credited if record.inr_credited is not None else "unknown",
                record.credit_date.isoformat() if record.credit_date else "unknown",
                record.payment_status,
                record.direct_fees_inr if record.direct_fees_inr is not None else "unknown",
                record.tax_provision_estimate_inr
                if record.tax_provision_estimate_inr is not None
                else "unknown",
                record.remittance_advice_reference or "unknown",
                record.bank_purpose_code or "unknown",
                record.accountant_notes or "",
                "|".join(hashes) or "unknown",
            ]
        )
    return stream.getvalue()


def update_reminder(
    reminder: ComplianceReminder,
    *,
    review_status: ReviewStatus,
    advice_reference: str | None,
    notes: str | None,
    expected_version: int,
) -> ComplianceReminder:
    if reminder.version != expected_version:
        raise ConflictError(
            "version_conflict",
            "compliance reminder was changed by another request",
            expected_version=expected_version,
            current_version=reminder.version,
        )
    if review_status in {ReviewStatus.CA_CONFIRMED, ReviewStatus.NOT_APPLICABLE} and not (
        advice_reference and advice_reference.strip()
    ):
        raise ConflictError(
            "recorded_advice_required",
            "CA confirmed and not-applicable statuses require a recorded advice reference",
        )
    reminder.review_status = review_status.value
    reminder.advice_reference = advice_reference
    reminder.notes = notes
    reminder.version += 1
    return reminder
