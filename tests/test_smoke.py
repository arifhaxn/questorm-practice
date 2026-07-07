"""Smoke tests: prove the full loop works on the scaffold.
Run with: pytest -q
Uses an isolated temp SQLite file so tests never touch dev data.
"""
import os
import tempfile

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mktemp(suffix='.db')}"

from fastapi.testclient import TestClient  # noqa: E402

from app.database import init_db  # noqa: E402
from app.main import app  # noqa: E402

init_db()
client = TestClient(app)

SAMPLE = {
    "ticket_id": "TKT-001",
    "complaint": "I sent 5000 taka to wrong number at 2pm",
    "language": "en",
    "channel": "in_app_chat",
    "user_type": "customer",
    "transaction_history": [{
        "transaction_id": "TXN-9101", "timestamp": "2026-04-14T14:08:22Z",
        "type": "transfer", "amount": 5000,
        "counterparty": "+8801719876543", "status": "completed",
    }],
}


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_analyze_persists_and_has_stored_at():
    r = client.post("/analyze-ticket", json=SAMPLE)
    assert r.status_code == 200
    body = r.json()
    assert body["ticket_id"] == "TKT-001"
    assert "stored_at" in body  # new required main-round field
    # confirm it landed in the queue
    lst = client.get("/tickets").json()
    assert lst["total"] >= 1


def test_empty_complaint_is_422():
    bad = {**SAMPLE, "ticket_id": "TKT-BAD", "complaint": "   "}
    assert client.post("/analyze-ticket", json=bad).status_code == 422


def test_missing_complaint_field_is_400():
    # Missing required field is schema-level -> 400 (NOT 422).
    bad = {k: v for k, v in SAMPLE.items() if k != "complaint"}
    bad["ticket_id"] = "TKT-NOCOMP"
    assert client.post("/analyze-ticket", json=bad).status_code == 400


def test_batch_partial_success_with_malformed():
    # 1 good + 1 malformed (missing complaint) must return 200 with partial counts,
    # NOT a whole-batch 400.
    batch = {"batch_id": "B2", "tickets": [
        {**SAMPLE, "ticket_id": "OK1"},
        {"ticket_id": "BAD1"},  # missing complaint
    ]}
    r = client.post("/analyze-batch", json=batch)
    assert r.status_code == 200
    b = r.json()
    assert b["total_submitted"] == 2
    assert b["total_succeeded"] == 1
    assert b["total_failed"] == 1
    bad = next(x for x in b["results"] if x["ticket_id"] == "BAD1")
    assert bad["status"] == "failed" and "complaint" in bad["error"].lower()


def test_status_update_and_survives_reread():
    client.post("/analyze-ticket", json={**SAMPLE, "ticket_id": "TKT-002"})
    r = client.patch("/tickets/TKT-002/status", json={"status": "in_progress"})
    assert r.status_code == 200
    assert client.get("/tickets/TKT-002").json()["status"] == "in_progress"


def test_batch_partial_success():
    batch = {"batch_id": "BATCH-001", "tickets": [
        {**SAMPLE, "ticket_id": "TKT-B1"},
        {**SAMPLE, "ticket_id": "TKT-B2"},
    ]}
    r = client.post("/analyze-batch", json=batch)
    assert r.status_code == 200
    b = r.json()
    assert b["total_submitted"] == 2 and b["total_succeeded"] == 2


def test_batch_over_20_is_422():
    batch = {"batch_id": "BIG", "tickets": [
        {**SAMPLE, "ticket_id": f"T{i}"} for i in range(21)
    ]}
    assert client.post("/analyze-batch", json=batch).status_code == 422


def test_analytics_endpoints_respond():
    assert client.get("/analytics/summary").status_code == 200
    assert client.get("/analytics/patterns").status_code == 200
    assert client.get("/analytics/timeline").status_code == 200


def test_soft_delete_hides_from_list():
    client.post("/analyze-ticket", json={**SAMPLE, "ticket_id": "TKT-DEL"})
    assert client.delete("/tickets/TKT-DEL").status_code == 200
    assert client.get("/tickets/TKT-DEL").status_code == 404
