from fastapi import APIRouter, HTTPException

from app.config import settings
from app.modules.batch import service
from app.schemas import AnalyzeBatchRequest, AnalyzeBatchResponse

router = APIRouter()


@router.post("/analyze-batch", response_model=AnalyzeBatchResponse)
async def analyze_batch(batch: AnalyzeBatchRequest):
    if len(batch.tickets) == 0:
        raise HTTPException(status_code=422, detail="batch must contain at least 1 ticket")
    if len(batch.tickets) > settings.batch_max_tickets:
        raise HTTPException(
            status_code=422,
            detail=f"batch exceeds max of {settings.batch_max_tickets} tickets",
        )
    return await service.process_batch(batch)
