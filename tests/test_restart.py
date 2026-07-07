"""Proves tickets survive a 'restart' — data written by one engine is readable
by a brand-new engine on the same file. This is an enforced hidden test; don't
assume it works, prove it.
"""
from sqlmodel import Session, SQLModel, create_engine

from app.models import Ticket


def test_data_survives_new_engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'restart.db'}"
    args = {"check_same_thread": False}

    # --- first process: write and "shut down" ---
    e1 = create_engine(url, connect_args=args)
    SQLModel.metadata.create_all(e1)
    with Session(e1) as s:
        s.add(Ticket(
            ticket_id="R1", complaint="restart me", evidence_verdict="consistent",
            case_type="wrong_transfer", severity="high",
            department="dispute_resolution", status="escalated",
        ))
        s.commit()
    e1.dispose()  # simulate service shutdown

    # --- "restart": brand-new engine, same file ---
    e2 = create_engine(url, connect_args=args)
    with Session(e2) as s:
        row = s.get(Ticket, "R1")
        assert row is not None
        assert row.status == "escalated"  # status persisted across restart
    e2.dispose()
