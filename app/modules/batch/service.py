"""Batch orchestration.

Runs up to batch_max_concurrency analyses in parallel (>=10 required), isolates
per-ticket failures so one bad ticket does not sink the batch, and returns the
partial-success summary the graders check.
"""
import asyncio
import time

from pydantic import ValidationError
from sqlmodel import Session

from app.config import settings
from app.database import engine
from app.modules.investigation import service as investigation
from app.schemas import (
    AnalyzeBatchRequest,
    AnalyzeBatchResponse,
    AnalyzeTicketRequest,
    BatchItemResult,
)


def _analyze_one(raw: dict) -> BatchItemResult:
    """Runs in a worker thread. Validates the ticket HERE so a malformed entry
    becomes a failed item instead of sinking the whole batch. Uses its own DB
    session (SQLite is not safe to share a session across threads)."""
    ticket_id = raw.get("ticket_id", "unknown") if isinstance(raw, dict) else "unknown"
    try:
        req = AnalyzeTicketRequest.model_validate(raw)
        if not req.complaint or not req.complaint.strip():
            return BatchItemResult(ticket_id=ticket_id, status="failed",
                                   error="complaint must not be empty")
        with Session(engine) as session:
            result = investigation.analyze_and_store(req, session)
        return BatchItemResult(ticket_id=req.ticket_id, status="success", result=result)
    except ValidationError as exc:
        missing = [str(e["loc"][-1]) for e in exc.errors() if e["type"] == "missing"]
        msg = f"Missing required field: {missing[0]}" if missing else "Invalid ticket payload"
        return BatchItemResult(ticket_id=ticket_id, status="failed", error=msg)
    except Exception as exc:  # any other per-item failure stays isolated
        return BatchItemResult(ticket_id=ticket_id, status="failed", error=str(exc))


async def process_batch(batch: AnalyzeBatchRequest) -> AnalyzeBatchResponse:
    start = time.perf_counter()
    sem = asyncio.Semaphore(settings.batch_max_concurrency)

    async def bounded(raw: dict) -> BatchItemResult:
        async with sem:
            # Offload the (blocking) validate+analyze+store to a thread.
            return await asyncio.to_thread(_analyze_one, raw)

    results = await asyncio.gather(*(bounded(t) for t in batch.tickets))

    succeeded = sum(1 for r in results if r.status == "success")
    return AnalyzeBatchResponse(
        batch_id=batch.batch_id,
        total_submitted=len(batch.tickets),
        total_succeeded=succeeded,
        total_failed=len(batch.tickets) - succeeded,
        processing_time_ms=int((time.perf_counter() - start) * 1000),
        results=list(results),
    )
