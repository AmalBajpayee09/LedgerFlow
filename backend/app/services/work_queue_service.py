"""Organization-scoped exception queue and audited ownership changes."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, case as sql_case, func, or_, select
from sqlalchemy.orm import Session

from app.domain.work_queue import ACTIVE_STATUSES, DEFAULT_SLA_HOURS, SLA_HOURS, as_utc, may_assign, sla_details
from app.models.identity import User
from app.models.reconciliation import ReconciliationException
from app.services.audit_service import record_audit
from app.services.auth_service import permissions_for

Case = ReconciliationException


def _permissions(user: User) -> set[str]:
    return permissions_for([link.role.code for link in user.role_links])


def eligible_assignees(session: Session, organisation_id: str) -> list[User]:
    users = session.scalars(select(User).where(
        User.organisation_id == organisation_id, User.is_active.is_(True)
    ).order_by(User.full_name, User.id)).all()
    return [user for user in users if "investigate" in _permissions(user)]


def _breached(now: datetime):
    # Compare the opening timestamp to per-severity cutoffs. This works in
    # PostgreSQL and the SQLite test database without database-specific intervals.
    bands = [
        and_(Case.severity == severity, Case.opened_at <= now - timedelta(hours=hours))
        for severity, hours in SLA_HOURS.items()
    ]
    bands.append(and_(Case.severity.not_in(list(SLA_HOURS)),
                      Case.opened_at <= now - timedelta(hours=DEFAULT_SLA_HOURS)))
    return or_(*bands)


def queue(session: Session, actor: User, *, page: int, page_size: int,
          assignment: str, overdue_only: bool, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    scopes = [Case.organisation_id == actor.organisation_id,
              Case.is_current.is_(True), Case.workflow_status.in_(ACTIVE_STATUSES)]
    if assignment == "mine":
        scopes.append(Case.assigned_to == actor.id)
    elif assignment == "unassigned":
        scopes.append(Case.assigned_to.is_(None))

    breached = _breached(now)
    base = select(Case).where(*scopes)
    count = lambda *extra: session.scalar(select(func.count()).select_from(Case).where(*scopes, *extra)) or 0
    total_active = count()
    breached_count = count(breached)
    unassigned_count = count(Case.assigned_to.is_(None))
    if overdue_only:
        base = base.where(breached)
    total = breached_count if overdue_only else total_active
    # Deliberately avoid comparing monetary amounts across currencies.
    rank = sql_case((Case.severity == "high", 0), (Case.severity == "medium", 1), else_=2)
    rows = session.scalars(base.order_by(
        sql_case((breached, 0), else_=1), rank, Case.opened_at, Case.id
    ).offset((page - 1) * page_size).limit(page_size)).all()

    assignee_ids = {row.assigned_to for row in rows if row.assigned_to}
    names = {}
    if assignee_ids:
        names = {user.id: user.full_name for user in session.scalars(select(User).where(
            User.organisation_id == actor.organisation_id, User.id.in_(assignee_ids)
        ))}
    return {
        "as_of": now, "page": page, "page_size": page_size, "total": total,
        "summary": {"active": total_active, "breached": breached_count, "unassigned": unassigned_count},
        "items": [{
            "id": row.id, "case_key": row.case_key, "root_cause": row.root_cause,
            "classification": row.classification, "workflow_status": row.workflow_status,
            "severity": row.severity, "currency": row.currency,
            "amount_at_risk": format(row.amount_at_risk, "f"), "opened_at": as_utc(row.opened_at),
            "assigned_to": row.assigned_to, "assignee_name": names.get(row.assigned_to),
            **sla_details(row.opened_at, row.severity, now),
        } for row in rows],
    }


class AssignmentError(ValueError):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code = status, code


def assign_case(session: Session, actor: User, case_id: str, target_id: str | None,
                request_id: str | None, reason: str) -> Case:
    # PostgreSQL row lock serializes simultaneous claims of one exception.
    row = session.scalar(select(Case).where(
        Case.id == case_id, Case.organisation_id == actor.organisation_id
    ).with_for_update())
    if row is None:
        raise AssignmentError(404, "not_found", "Exception not found")
    if not row.is_current or row.workflow_status not in ACTIVE_STATUSES:
        raise AssignmentError(409, "case_closed", "Only current active cases can be assigned")
    manager = "approve" in _permissions(actor) or "admin" in _permissions(actor)
    if not may_assign(actor.id, row.assigned_to, target_id, manager=manager):
        raise AssignmentError(409, "assignment_conflict", "The case is owned by another investigator or requires a reviewer to reassign")
    if target_id is not None:
        target = session.scalar(select(User).where(
            User.id == target_id, User.organisation_id == actor.organisation_id, User.is_active.is_(True)
        ))
        if target is None or "investigate" not in _permissions(target):
            raise AssignmentError(400, "invalid_assignee", "Choose an active investigator in this organisation")
    if row.assigned_to == target_id:
        return row  # Idempotent replay, no duplicated audit event.
    previous = row.assigned_to
    row.assigned_to = target_id
    row.updated_at = datetime.now(timezone.utc)
    record_audit(session, organisation_id=actor.organisation_id, actor_id=actor.id,
                 action="exception.assignment_changed", entity_type="reconciliation_exception",
                 entity_id=row.id, summary={"from": previous, "to": target_id},
                 reason=reason, request_id=request_id)
    session.commit()
    session.refresh(row)
    return row
