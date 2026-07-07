"""Persistence model. One row per analyzed ticket.

Fields are chosen so that:
  - the GET /tickets and detail views can be served directly,
  - the analytics summary/timeline can aggregate,
  - pattern detection can query by counterparty / case_type / severity / time.
"""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Column, JSON
from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Ticket(SQLModel, table=True):
    __tablename__ = "tickets"

    # Client-provided, unique. Primary key keeps re-submits idempotent-ish.
    ticket_id: str = Field(primary_key=True, index=True)

    # ---- Original request context (needed for the detail view) ----
    complaint: str
    language: Optional[str] = None
    channel: Optional[str] = None
    user_type: Optional[str] = None
    campaign_context: Optional[str] = None
    transaction_history: list = Field(default_factory=list, sa_column=Column(JSON))

    # ---- Investigation result (from the prelim brain) ----
    relevant_transaction_id: Optional[str] = None
    evidence_verdict: str = Field(index=True)
    case_type: str = Field(index=True)
    severity: str = Field(index=True)
    department: str = Field(index=True)
    agent_summary: str = ""
    recommended_next_action: str = ""
    customer_reply: str = ""
    human_review_required: bool = Field(default=False, index=True)
    confidence: float = 0.0
    reason_codes: list = Field(default_factory=list, sa_column=Column(JSON))

    # Derived value used by counterparty_spike pattern detection.
    relevant_counterparty: Optional[str] = Field(default=None, index=True)

    # ---- Operations state ----
    status: str = Field(default="open", index=True)
    agent_note: Optional[str] = None
    is_deleted: bool = Field(default=False, index=True)

    # ---- Timestamps ----
    # stored_at is the event time used by timeline + pattern windows.
    stored_at: datetime = Field(default_factory=_utcnow, index=True)
    updated_at: datetime = Field(default_factory=_utcnow)
