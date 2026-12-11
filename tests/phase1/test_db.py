"""Phase 1 database tests — TC-01-P1-DB-01..04."""
from sqlalchemy import func, select

from app.models import ApplicationStatus, Document, LoanApplication, StatusHistory


def test_tc_01_p1_db_01_application_persisted(db_session, application, application_payload):
    """TC-01-P1-DB-01: the created LoanApplication row is persisted with defaults."""
    row = db_session.get(LoanApplication, application["id"])

    assert row is not None
    assert row.status == ApplicationStatus.submitted
    assert row.amount_requested == application_payload["amount_requested"]
    assert row.submitted_at is not None


def test_tc_01_p1_db_02_status_history_recorded(client, auth_headers, db_session, application):
    """TC-01-P1-DB-02: a status update leaves two ordered StatusHistory rows with changed_by."""
    response = client.patch(
        f"/api/v1/applications/{application['id']}/status",
        json={"new_status": "under_review", "remarks": "Documents received"},
        headers=auth_headers,
    )
    assert response.status_code == 200

    history = db_session.scalars(
        select(StatusHistory)
        .where(StatusHistory.application_id == application["id"])
        .order_by(StatusHistory.id)
    ).all()

    assert len(history) == 2
    assert history[0].old_status is None
    assert history[0].new_status == ApplicationStatus.submitted
    assert history[1].old_status == ApplicationStatus.submitted
    assert history[1].new_status == ApplicationStatus.under_review
    assert history[1].changed_by == "officer@test.com"


def test_tc_01_p1_db_03_document_persisted(client, auth_headers, db_session, application):
    """TC-01-P1-DB-03: an uploaded Document is linked to its application with verified=False."""
    response = client.post(
        f"/api/v1/applications/{application['id']}/documents",
        json={"doc_type": "id_proof", "file_name": "aadhaar.pdf"},
        headers=auth_headers,
    )
    assert response.status_code == 201

    document = db_session.get(Document, response.json()["id"])
    assert document is not None
    assert document.application_id == application["id"]
    assert document.verified is False


def test_tc_01_p1_db_04_cascade_delete_documents(client, auth_headers, db_session, application):
    """TC-01-P1-DB-04: deleting a LoanApplication cascade-deletes its Document rows."""
    for doc_type in ("id_proof", "income_proof"):
        client.post(
            f"/api/v1/applications/{application['id']}/documents",
            json={"doc_type": doc_type, "file_name": f"{doc_type}.pdf"},
            headers=auth_headers,
        )
    count_docs = select(func.count(Document.id)).where(Document.application_id == application["id"])
    assert db_session.scalar(count_docs) == 2

    db_session.delete(db_session.get(LoanApplication, application["id"]))
    db_session.commit()

    assert db_session.scalar(count_docs) == 0
