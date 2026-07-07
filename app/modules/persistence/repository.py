"""All ticket DB access. Keeps SQL out of routers so ownership stays clean."""
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Session, desc, select

from app.models import Ticket
from app.schemas import AnalyzeTicketRequest

# Severity ordering for "highest first" sorts.
_SEVERITY_RANK = {"critical": 4, "high": 3, "medium": 2, "low": 1}


def upsert_ticket(session: Session, req: AnalyzeTicketRequest, result: dict, stored_at: datetime) -> Ticket:
    existing = session.get(Ticket, req.ticket_id)
    if existing is None:
        existing = Ticket(ticket_id=req.ticket_id)

    existing.complaint = req.complaint
    existing.language = req.language
    existing.channel = req.channel
    existing.user_type = req.user_type
    existing.campaign_context = req.campaign_context
    existing.transaction_history = [t.model_dump() for t in req.transaction_history]

    for k in (
        "relevant_transaction_id", "evidence_verdict", "case_type", "severity",
        "department", "agent_summary", "recommended_next_action", "customer_reply",
        "human_review_required", "confidence", "reason_codes", "relevant_counterparty",
    ):
        setattr(existing, k, result.get(k))

    existing.stored_at = stored_at
    existing.updated_at = stored_at
    if existing.status is None:
        existing.status = "open"

    session.add(existing)
    session.commit()
    session.refresh(existing)
    return existing


def get_ticket(session: Session, ticket_id: str, include_deleted: bool = False) -> Optional[Ticket]:
    t = session.get(Ticket, ticket_id)
    if t is None or (t.is_deleted and not include_deleted):
        return None
    return t


def list_tickets(
    session: Session,
    *,
    page: int = 1,
    limit: int = 20,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    case_type: Optional[str] = None,
    department: Optional[str] = None,
    human_review_required: Optional[bool] = None,
    sort_by: str = "timestamp",
    order: str = "desc",
) -> tuple[int, list[Ticket]]:
    stmt = select(Ticket).where(Ticket.is_deleted == False)  # noqa: E712

    if status is not None:
        stmt = stmt.where(Ticket.status == status)
    if severity is not None:
        stmt = stmt.where(Ticket.severity == severity)
    if case_type is not None:
        stmt = stmt.where(Ticket.case_type == case_type)
    if department is not None:
        stmt = stmt.where(Ticket.department == department)
    if human_review_required is not None:
        stmt = stmt.where(Ticket.human_review_required == human_review_required)

    all_rows = session.exec(stmt).all()
    total = len(all_rows)

    reverse = order == "desc"
    if sort_by == "severity":
        all_rows.sort(key=lambda t: _SEVERITY_RANK.get(t.severity, 0), reverse=reverse)
    else:  # timestamp
        all_rows.sort(key=lambda t: t.stored_at, reverse=reverse)

    start = (page - 1) * limit
    return total, all_rows[start:start + limit]


def update_status(session: Session, ticket_id: str, status: str, agent_note: Optional[str]) -> Optional[Ticket]:
    t = get_ticket(session, ticket_id)
    if t is None:
        return None
    t.status = status
    if agent_note is not None:
        t.agent_note = agent_note
    t.updated_at = datetime.now(timezone.utc)
    session.add(t)
    session.commit()
    session.refresh(t)
    return t


def soft_delete(session: Session, ticket_id: str) -> Optional[Ticket]:
    t = get_ticket(session, ticket_id)
    if t is None:
        return None
    t.is_deleted = True
    t.updated_at = datetime.now(timezone.utc)
    session.add(t)
    session.commit()
    return t


def all_active(session: Session) -> list[Ticket]:
    """Every non-deleted ticket — used by analytics + patterns."""
    return session.exec(select(Ticket).where(Ticket.is_deleted == False)).all()  # noqa: E712
