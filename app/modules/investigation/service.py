"""Investigation service.

This is the ADAPTER between your working prelim engine and the storage layer.
Member 1: replace `run_prelim_engine` with a call into your existing brain.
Everything else (persist, stored_at, safety scrub) is already wired.
"""
from datetime import datetime, timezone

from sqlmodel import Session

from app.modules.investigation import engine
from app.modules.persistence import repository
from app.modules.safety import guards
from app.schemas import AnalyzeTicketRequest, AnalyzeTicketResponse


def run_prelim_engine(req: AnalyzeTicketRequest) -> dict:
    """Adapter into the real investigation engine (Groq LLM classifier).

    Returns a dict with all prelim response fields; enum values are already
    coerced to the contract and the call never raises for engine/parse errors
    (it degrades to a safe, human-review-required classification).
    """
    return engine.classify(req)


def analyze_and_store(req: AnalyzeTicketRequest, session: Session) -> AnalyzeTicketResponse:
    """Full pipeline: analyze -> safety scrub -> persist -> return with stored_at."""
    result = run_prelim_engine(req)

    # Safety pass on every generated text field.
    for f in ("agent_summary", "recommended_next_action", "customer_reply"):
        result[f] = guards.scrub_generated_text(f, result[f])

    stored_at = datetime.now(timezone.utc)
    repository.upsert_ticket(session, req, result, stored_at)

    return AnalyzeTicketResponse(
        ticket_id=req.ticket_id,
        stored_at=stored_at,
        **{k: result[k] for k in (
            "relevant_transaction_id", "evidence_verdict", "case_type", "severity",
            "department", "agent_summary", "recommended_next_action", "customer_reply",
            "human_review_required", "confidence", "reason_codes",
        )},
    )
