"""Investigation service.

This is the ADAPTER between your working prelim engine and the storage layer.
Member 1: replace `run_prelim_engine` with a call into your existing brain.
Everything else (persist, stored_at, safety scrub) is already wired.
"""
from datetime import datetime, timezone

from sqlmodel import Session

from app.modules.persistence import repository
from app.modules.safety import guards
from app.schemas import AnalyzeTicketRequest, AnalyzeTicketResponse


def run_prelim_engine(req: AnalyzeTicketRequest) -> dict:
    """PLACEHOLDER for the prelim investigation engine.

    Member 1: call your real analyzer here and return a dict with all the
    prelim response fields. The deterministic stub below just lets the whole
    system run end-to-end before wiring.
    """
    first_txn = req.transaction_history[0] if req.transaction_history else None
    return {
        "relevant_transaction_id": first_txn.transaction_id if first_txn else None,
        "evidence_verdict": "consistent",
        "case_type": "wrong_transfer",
        "severity": "high",
        "department": "dispute_resolution",
        "agent_summary": "Auto-generated summary (stub). Wire prelim engine here.",
        "recommended_next_action": "Verify the transaction and route for review.",
        "customer_reply": "We have recorded your concern and will investigate through official channels.",
        "human_review_required": True,
        "confidence": 0.90,
        "reason_codes": ["stub"],
        "relevant_counterparty": first_txn.counterparty if first_txn else None,
    }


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
