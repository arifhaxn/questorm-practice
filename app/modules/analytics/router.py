from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.config import settings
from app.database import get_session
from app.modules.analytics import patterns, service
from app.schemas import PatternsResponse, SummaryResponse, TimelineResponse

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=SummaryResponse)
def summary(session: Session = Depends(get_session)):
    return service.build_summary(session)


@router.get("/patterns", response_model=PatternsResponse)
def get_patterns(session: Session = Depends(get_session)):
    return patterns.detect_patterns(session, settings.pattern_min_tickets)


@router.get("/timeline", response_model=TimelineResponse)
def timeline(session: Session = Depends(get_session)):
    return service.build_timeline(session)
