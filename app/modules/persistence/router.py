from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from app.database import get_session
from app.modules.persistence import repository
from app.schemas import (
    StatusUpdateRequest,
    TicketDetailResponse,
    TicketListItem,
    TicketListResponse,
)

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.get("", response_model=TicketListResponse)
def list_tickets(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    severity: Optional[str] = None,
    case_type: Optional[str] = None,
    department: Optional[str] = None,
    human_review_required: Optional[bool] = None,
    sort_by: str = Query("timestamp", pattern="^(timestamp|severity)$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    session: Session = Depends(get_session),
):
    total, rows = repository.list_tickets(
        session, page=page, limit=limit, status=status, severity=severity,
        case_type=case_type, department=department,
        human_review_required=human_review_required, sort_by=sort_by, order=order,
    )
    return TicketListResponse(
        total=total, page=page, limit=limit,
        tickets=[TicketListItem(
            ticket_id=t.ticket_id, case_type=t.case_type, severity=t.severity,
            department=t.department, status=t.status,
            human_review_required=t.human_review_required,
            evidence_verdict=t.evidence_verdict, stored_at=t.stored_at,
        ) for t in rows],
    )


@router.get("/{ticket_id}", response_model=TicketDetailResponse)
def get_ticket(ticket_id: str, session: Session = Depends(get_session)):
    t = repository.get_ticket(session, ticket_id)
    if t is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return t


@router.patch("/{ticket_id}/status", response_model=TicketDetailResponse)
def update_status(ticket_id: str, body: StatusUpdateRequest, session: Session = Depends(get_session)):
    t = repository.update_status(session, ticket_id, body.status.value, body.agent_note)
    if t is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return t


@router.delete("/{ticket_id}")
def delete_ticket(ticket_id: str, session: Session = Depends(get_session)):
    t = repository.soft_delete(session, ticket_id)
    if t is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return {"ticket_id": ticket_id, "deleted": True}
