from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.database import get_session
from app.modules.investigation import service
from app.schemas import AnalyzeTicketRequest, AnalyzeTicketResponse

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("/analyze-ticket", response_model=AnalyzeTicketResponse)
def analyze_ticket(req: AnalyzeTicketRequest, session: Session = Depends(get_session)):
    if not req.complaint or not req.complaint.strip():
        # 422 = semantically invalid (empty complaint)
        raise HTTPException(status_code=422, detail="complaint must not be empty")
    return service.analyze_and_store(req, session)
