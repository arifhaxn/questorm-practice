"""Pattern detection from real stored ticket history.

This is a TIE-BREAKER (#2) and 10% of score. It must be COMPUTED, never mocked.
The graders submit a crafted ticket sequence and then call /analytics/patterns.

counterparty_spike is FULLY IMPLEMENTED below as the reference pattern — it
shows the time-window query approach. Members 1 & 2: implement the two
remaining REQUIRED detectors (case_type_spike, fraud_signal_cluster) following
the same shape. high_value_cluster / department_overload are bonus.

REQUIRED triggers (Section 10.1):
  counterparty_spike ..... same counterparty in 5+ tickets within any 2h window
  case_type_spike ........ a case_type count in last 60m > 200% of prior 60m
  fraud_signal_cluster ... 3+ phishing_or_social_engineering within any 60m window (critical)
"""
from datetime import datetime, timezone
from itertools import count

from sqlmodel import Session

from app.modules.persistence import repository
from app.modules.safety import guards
from app.schemas import Pattern, PatternsResponse

_id_counter = count(1)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _pattern_id() -> str:
    return f"PAT-{next(_id_counter):03d}"


def detect_counterparty_spike(rows) -> list[Pattern]:
    """Same counterparty value in 5+ stored tickets within any 2-hour window."""
    patterns: list[Pattern] = []
    by_cp: dict[str, list] = {}
    for t in rows:
        if t.relevant_counterparty:
            by_cp.setdefault(t.relevant_counterparty, []).append(t)

    for counterparty, group in by_cp.items():
        group.sort(key=lambda t: _aware(t.stored_at))
        # sliding 2h window
        left = 0
        for right in range(len(group)):
            while _aware(group[right].stored_at) - _aware(group[left].stored_at) > _2h():
                left += 1
            window = group[left:right + 1]
            if len(window) >= 5:
                masked = guards.mask_counterparty(counterparty)
                patterns.append(Pattern(
                    pattern_id=_pattern_id(),
                    pattern_type="counterparty_spike",
                    description=f"{masked} appears in {len(window)} complaints within a 2-hour window",
                    severity="high",
                    affected_ticket_ids=[t.ticket_id for t in window],
                    recommended_action="Flag counterparty for fraud review",
                    detected_at=_now(),
                ))
                break  # one pattern per counterparty is enough
    return patterns


def _2h():
    from datetime import timedelta
    return timedelta(hours=2)


def detect_case_type_spike(rows) -> list[Pattern]:
    """TODO(team): a case_type's count in the last 60 min exceeds 200% of the
    prior 60-min count. Compare two adjacent 60-minute windows per case_type."""
    return []


def detect_fraud_signal_cluster(rows) -> list[Pattern]:
    """TODO(team): 3+ phishing_or_social_engineering tickets within any 60-min
    window. Severity: critical. Same sliding-window shape as counterparty_spike."""
    return []


def detect_patterns(session: Session, min_tickets: int) -> PatternsResponse:
    rows = repository.all_active(session)
    patterns: list[Pattern] = []

    if len(rows) >= min_tickets:
        patterns += detect_counterparty_spike(rows)
        patterns += detect_case_type_spike(rows)
        patterns += detect_fraud_signal_cluster(rows)

    # Final safety net: never let raw PII escape in any description.
    for p in patterns:
        p.description = guards.mask_pii_in_text(p.description)

    return PatternsResponse(
        generated_at=_now(),
        ticket_count_analyzed=len(rows),
        patterns=patterns,
    )
