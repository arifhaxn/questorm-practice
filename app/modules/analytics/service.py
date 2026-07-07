"""Analytics aggregations computed from REAL stored data (not mocked)."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from sqlmodel import Session

from app.modules.persistence import repository
from app.schemas import SummaryResponse, TimelineBucket, TimelineResponse

_SEVERITIES = ("low", "medium", "high", "critical")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def build_summary(session: Session) -> SummaryResponse:
    rows = repository.all_active(session)
    by_status = Counter(t.status for t in rows)
    by_severity = Counter(t.severity for t in rows)
    by_case_type = Counter(t.case_type for t in rows)
    by_department = Counter(t.department for t in rows)
    confidences = [t.confidence for t in rows if t.confidence is not None]

    return SummaryResponse(
        total_tickets=len(rows),
        by_status=dict(by_status),
        by_severity=dict(by_severity),
        by_case_type=dict(by_case_type),
        by_department=dict(by_department),
        human_review_pending=sum(1 for t in rows if t.human_review_required and t.status != "resolved"),
        average_confidence=round(sum(confidences) / len(confidences), 4) if confidences else 0.0,
        generated_at=_now(),
    )


def build_timeline(session: Session) -> TimelineResponse:
    rows = repository.all_active(session)
    now = _now().replace(minute=0, second=0, microsecond=0)
    window_start = now - timedelta(hours=23)

    buckets: dict[datetime, Counter] = defaultdict(Counter)
    for t in rows:
        ts = t.stored_at
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if ts < window_start:
            continue
        hour = ts.replace(minute=0, second=0, microsecond=0)
        buckets[hour][t.severity] += 1

    data = []
    for i in range(24):  # emit all 24 hours, even empty ones
        hour = window_start + timedelta(hours=i)
        counts = buckets.get(hour, Counter())
        data.append(TimelineBucket(
            hour=hour,
            total=sum(counts.values()),
            by_severity={s: counts.get(s, 0) for s in _SEVERITIES},
        ))

    return TimelineResponse(period="last_24_hours", granularity="hourly", data=data)
