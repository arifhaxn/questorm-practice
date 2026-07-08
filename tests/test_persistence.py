"""Phase 2 persistence tests (B2, step 3).

Hardens the queue/dashboard persistence contract:
  - GET /tickets filters by severity (returns ONLY that severity),
  - sort_by=severity&order=desc puts critical first,
  - a soft-deleted ticket is gone from the list AND 404s on detail,
  - a PATCHed status is durable — a brand-new DB session still sees it,
  - the list endpoint serves the 8-field LIST schema, not the detail schema.

Rows are inserted directly through the app engine with KNOWN severities so the
ordering/filter assertions are deterministic (the real classifier is an LLM and
would not give us a stable spread of severities). The HTTP surface is exercised
through TestClient, so router + repository are both under test.
"""
from sqlmodel import Session, select

from fastapi.testclient import TestClient

from app.database import engine, init_db
from app.main import app
from app.models import Ticket

init_db()
client = TestClient(app)

# 8 fields the LIST schema (TicketListItem) is allowed to expose — nothing more.
LIST_FIELDS = {
    "ticket_id", "case_type", "severity", "department", "status",
    "human_review_required", "evidence_verdict", "stored_at",
}


def _insert(ticket_id: str, *, severity: str = "high", status: str = "open",
            is_deleted: bool = False) -> None:
    """Insert one contract-valid ticket row directly (deterministic severity)."""
    with Session(engine) as s:
        row = s.get(Ticket, ticket_id)
        if row is None:
            row = Ticket(ticket_id=ticket_id, complaint="persistence test")
        row.evidence_verdict = "consistent"
        row.case_type = "wrong_transfer"
        row.severity = severity
        row.department = "dispute_resolution"
        row.status = status
        row.human_review_required = False
        row.is_deleted = is_deleted
        s.add(row)
        s.commit()


def _list(**params):
    params.setdefault("limit", 100)
    r = client.get("/tickets", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_filter_by_severity_returns_only_that_severity():
    _insert("PERS-F-CRIT", severity="critical")
    _insert("PERS-F-HIGH", severity="high")
    _insert("PERS-F-LOW", severity="low")

    body = _list(severity="critical")
    ids = {t["ticket_id"] for t in body["tickets"]}

    # Every returned row is critical — no leakage of other severities.
    assert all(t["severity"] == "critical" for t in body["tickets"])
    assert "PERS-F-CRIT" in ids
    assert "PERS-F-HIGH" not in ids
    assert "PERS-F-LOW" not in ids


def test_sort_by_severity_desc_returns_critical_first():
    _insert("PERS-S-LOW", severity="low")
    _insert("PERS-S-MED", severity="medium")
    _insert("PERS-S-CRIT", severity="critical")

    body = _list(sort_by="severity", order="desc")
    assert body["tickets"], "expected at least one ticket"
    # Highest severity must lead the list.
    assert body["tickets"][0]["severity"] == "critical"

    # Sanity: ascending puts the lowest present severity first.
    asc = _list(sort_by="severity", order="asc")
    ranks = {"low": 1, "medium": 2, "high": 3, "critical": 4}
    first_rank = ranks[asc["tickets"][0]["severity"]]
    assert first_rank <= ranks[asc["tickets"][-1]["severity"]]


def test_soft_deleted_ticket_absent_from_list_and_404_on_detail():
    _insert("PERS-DEL", severity="high")
    # Present before delete.
    assert "PERS-DEL" in {t["ticket_id"] for t in _list()["tickets"]}

    assert client.delete("/tickets/PERS-DEL").status_code == 200

    # Gone from the list...
    assert "PERS-DEL" not in {t["ticket_id"] for t in _list()["tickets"]}
    # ...and 404 on detail.
    assert client.get("/tickets/PERS-DEL").status_code == 404

    # Soft, not hard: the row still exists in the DB with is_deleted=True.
    with Session(engine) as s:
        row = s.get(Ticket, "PERS-DEL")
        assert row is not None and row.is_deleted is True


def test_status_update_survives_fresh_db_session():
    _insert("PERS-STATUS", severity="high", status="open")

    r = client.patch("/tickets/PERS-STATUS/status",
                     json={"status": "in_progress", "agent_note": "picked up"})
    assert r.status_code == 200
    assert r.json()["status"] == "in_progress"

    # A brand-new session (fresh identity map) must read the committed value,
    # proving the update was persisted, not just cached on the request session.
    with Session(engine) as s:
        row = s.exec(select(Ticket).where(Ticket.ticket_id == "PERS-STATUS")).one()
        assert row.status == "in_progress"
        assert row.agent_note == "picked up"


def test_list_uses_list_schema_not_detail_schema():
    _insert("PERS-SCHEMA", severity="high")
    item = next(t for t in _list()["tickets"] if t["ticket_id"] == "PERS-SCHEMA")
    # Exactly the 8 list fields — no complaint / agent_summary / customer_reply
    # (those belong to the heavier detail schema and must not leak into the list).
    assert set(item.keys()) == LIST_FIELDS


def test_limit_is_capped_at_100():
    # limit > 100 violates the Query(le=100) bound -> schema-level 400.
    assert client.get("/tickets", params={"limit": 101}).status_code == 400
    # 100 is allowed.
    assert client.get("/tickets", params={"limit": 100}).status_code == 200
