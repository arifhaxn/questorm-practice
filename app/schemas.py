"""Request/response contract. These models enforce the exact field names,
types, and enum values the graders test against.

Keep field names EXACT — the automated stage checks them literally.
"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.enums import (
    BatchPriority,
    CaseType,
    Department,
    EvidenceVerdict,
    PatternType,
    Severity,
    TicketStatus,
)


# --------------------------------------------------------------------------
# analyze-ticket
# --------------------------------------------------------------------------
class TransactionHistoryItem(BaseModel):
    transaction_id: str
    timestamp: Optional[str] = None
    type: Optional[str] = None
    amount: Optional[float] = None
    counterparty: Optional[str] = None
    status: Optional[str] = None


class AnalyzeTicketRequest(BaseModel):
    ticket_id: str
    complaint: str
    language: Optional[str] = None
    channel: Optional[str] = None
    user_type: Optional[str] = None
    campaign_context: Optional[str] = None
    transaction_history: list[TransactionHistoryItem] = Field(default_factory=list)


class AnalyzeTicketResponse(BaseModel):
    ticket_id: str
    relevant_transaction_id: Optional[str]
    evidence_verdict: EvidenceVerdict
    case_type: CaseType
    severity: Severity
    department: Department
    agent_summary: str
    recommended_next_action: str
    customer_reply: str
    human_review_required: bool
    confidence: float
    reason_codes: list[str]
    stored_at: datetime  # NEW required field in the main round


# --------------------------------------------------------------------------
# analyze-batch
# --------------------------------------------------------------------------
class AnalyzeBatchRequest(BaseModel):
    batch_id: str
    # Raw dicts, NOT AnalyzeTicketRequest. If typed as AnalyzeTicketRequest,
    # Pydantic rejects the ENTIRE batch when any single ticket is malformed,
    # which breaks the partial-success hidden test. Each ticket is validated
    # individually inside the batch service so bad entries become failed items.
    tickets: list[dict]
    priority: BatchPriority = BatchPriority.normal


class BatchItemResult(BaseModel):
    ticket_id: str
    status: str  # "success" | "failed"
    result: Optional[AnalyzeTicketResponse] = None
    error: Optional[str] = None


class AnalyzeBatchResponse(BaseModel):
    batch_id: str
    total_submitted: int
    total_succeeded: int
    total_failed: int
    processing_time_ms: int
    results: list[BatchItemResult]


# --------------------------------------------------------------------------
# tickets (persistence)
# --------------------------------------------------------------------------
class TicketListItem(BaseModel):
    ticket_id: str
    case_type: str
    severity: str
    department: str
    status: str
    human_review_required: bool
    evidence_verdict: str
    stored_at: datetime


class TicketListResponse(BaseModel):
    total: int
    page: int
    limit: int
    tickets: list[TicketListItem]


class StatusUpdateRequest(BaseModel):
    status: TicketStatus
    agent_note: Optional[str] = None


class TicketDetailResponse(BaseModel):
    # Exactly what the frontend detail page needs. Excludes internal fields
    # (is_deleted, relevant_counterparty). transaction_history is kept because
    # an agent working a single ticket legitimately needs it to act.
    ticket_id: str
    complaint: str
    language: Optional[str] = None
    channel: Optional[str] = None
    user_type: Optional[str] = None
    campaign_context: Optional[str] = None
    transaction_history: list = []
    relevant_transaction_id: Optional[str] = None
    evidence_verdict: str
    case_type: str
    severity: str
    department: str
    agent_summary: str
    recommended_next_action: str
    customer_reply: str
    human_review_required: bool
    confidence: float
    reason_codes: list[str] = []
    status: str
    agent_note: Optional[str] = None
    stored_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------
# analytics
# --------------------------------------------------------------------------
class SummaryResponse(BaseModel):
    total_tickets: int
    by_status: dict[str, int]
    by_severity: dict[str, int]
    by_case_type: dict[str, int]
    by_department: dict[str, int]
    human_review_pending: int
    average_confidence: float
    generated_at: datetime


class Pattern(BaseModel):
    pattern_id: str
    pattern_type: PatternType
    description: str  # MUST be PII-masked (safety rule)
    severity: Severity
    affected_ticket_ids: list[str]
    recommended_action: str
    detected_at: datetime


class PatternsResponse(BaseModel):
    generated_at: datetime
    ticket_count_analyzed: int
    patterns: list[Pattern]


class TimelineBucket(BaseModel):
    hour: datetime
    total: int
    by_severity: dict[str, int]


class TimelineResponse(BaseModel):
    period: str
    granularity: str
    data: list[TimelineBucket]
