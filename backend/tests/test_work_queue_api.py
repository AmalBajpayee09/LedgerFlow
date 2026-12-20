"""API regression checks: filtering, permissions and audit idempotency."""

from datetime import datetime, timedelta, timezone


from app.database import SessionLocal
from app.models.reconciliation import ReconciliationException


def login(client, role):
    credentials = {"analyst": "DemoAnalyst#2026", "reviewer": "DemoReviewer#2026", "auditor": "DemoAuditor#2026"}
    response = client.post("/api/v1/auth/login", json={"email": f"{role}@ledgerflow.demo", "password": credentials[role]})
    assert response.status_code == 200, response.text
    body = response.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]["id"]


def test_queue_bounded_active_cases_and_real_clock(client):
    analyst, _ = login(client, "analyst")
    assert client.get("/api/v1/work-queue").status_code == 401
    assert client.get("/api/v1/work-queue?page_size=201", headers=analyst).status_code == 422
    response = client.get("/api/v1/work-queue?page_size=1", headers=analyst)
    assert response.status_code == 200, response.text
    data = response.json()
    assert len(data["items"]) == 1
    assert data["summary"]["active"] == data["total"]
    case_id = data["items"][0]["id"]
    with SessionLocal() as session:
        row = session.get(ReconciliationException, case_id)
        original = row.opened_at
        row.opened_at = datetime.now(timezone.utc) - timedelta(days=10)
        session.commit()
    try:
        old = client.get("/api/v1/work-queue?overdue_only=true&page_size=200", headers=analyst).json()
        assert case_id in {row["id"] for row in old["items"]}
        assert all(row["sla_status"] == "breached" for row in old["items"])
        assert old["total"] == old["summary"]["breached"]
        assert all(row["workflow_status"] in ("open", "under_investigation") for row in old["items"])
    finally:
        with SessionLocal() as session:
            row = session.get(ReconciliationException, case_id)
            row.opened_at = original
            session.commit()


def test_claim_release_reassign_audit_and_conflict(client):
    analyst, analyst_id = login(client, "analyst")
    reviewer, reviewer_id = login(client, "reviewer")
    auditor, auditor_id = login(client, "auditor")
    items = client.get("/api/v1/work-queue?assignment=unassigned", headers=analyst).json()["items"]
    case_id = items[0]["id"]
    url = f"/api/v1/exceptions/{case_id}/assignment"
    change = lambda headers, target: client.put(url, headers=headers, json={"assignee_id": target, "reason": "Test assignment"})
    audit_count = lambda: client.get("/api/v1/audit-events?action=exception.assignment_changed", headers=analyst).json()["total"]
    assert client.get("/api/v1/work-queue", headers=auditor).status_code == 200
    assert change(auditor, auditor_id).status_code == 403
    before = audit_count()
    assert change(analyst, analyst_id).json()["assigned_to"] == analyst_id
    assert change(analyst, analyst_id).status_code == 200
    assert audit_count() == before + 1
    mine = client.get("/api/v1/work-queue?assignment=mine&page_size=200", headers=analyst).json()
    assert case_id in {row["id"] for row in mine["items"]}
    candidates = client.get("/api/v1/work-queue/assignees", headers=reviewer).json()["items"]
    assert reviewer_id in {row["id"] for row in candidates}
    assert auditor_id not in {row["id"] for row in candidates}
    assert change(reviewer, auditor_id).status_code == 400
    assert change(reviewer, reviewer_id).json()["assigned_to"] == reviewer_id
    assert change(analyst, analyst_id).status_code == 409
    assert change(analyst, None).status_code == 409
    assert change(reviewer, None).json()["assigned_to"] is None
    assert audit_count() == before + 3
