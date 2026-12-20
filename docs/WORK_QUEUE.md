# Exception work queue

The queue is an operational investigation workflow, not a second calculation of
financial exposure. It reads current open and under-investigation exceptions
from the authenticated user's organization. Resolved, written-off, and
noncurrent cases are excluded.

## Service-level targets

| Severity | Time from case opening |
| --- | --- |
| High | 24 hours |
| Medium | 72 hours |
| Low (or unrecognized) | 168 hours |

Deadlines use actual UTC case opening timestamps, not the synthetic financial
business date used by reconciliation. Within 24 hours of a future deadline the
case is due soon; at the exact deadline it is breached. The SLA clock does not
pause while assigned or under investigation. These are demonstration targets,
not regulatory requirements. No overdue case is automatically written off.

The queue sorts breached cases first, then severity (high, medium, low),
oldest opening time, and case ID as a stable tie-breaker. Monetary exposure
remains in its original currency; no mixed-currency risk sum is computed.

## API

All routes require a valid authenticated user.

- `GET /api/v1/work-queue?page=1&page_size=25&assignment=all&overdue_only=false`
  - assignment: all, mine, unassigned
  - page size: 1–200
  - summary counts apply to the selected assignment scope, before the overdue
    filter; total counts the displayed filter.
- `GET /api/v1/work-queue/assignees`: active users in the same organization who
  can investigate (requires investigate permission).
- `PUT /api/v1/exceptions/{id}/assignment`: JSON
  `{"assignee_id":"USER_ID","reason":"Investigate settlement gap"}`;
  use `null` to release. The existing case ID and user ID come from the API.

Finance analysts may claim an unassigned case for themselves and release their
own case. Reviewers and administrators may also reassign to another eligible
investigator. Read-only auditors cannot change assignments. Cross-organization
cases return 404; ineligible owners return 400; claim conflicts and closed
cases return 409.

PostgreSQL uses a row lock when changing ownership. The assignment and audit
event commit together, and an identical assignment does not produce a second
audit event. Assigning does not change exposure, classification, workflow status
or human resolution flags. Reconciliation still controls financial matching;
investigation status changes remain a separate workflow.

## UI walkthrough

1. Sign in as the demo analyst.
2. Open **Work queue**. Filter Unassigned or Breached only.
3. Claim a case, then select Assigned to me to see it.
4. Release it when you are no longer the investigator.
5. Sign in as the reviewer to see the assignee selector.
6. Open Audit trail to inspect `exception.assignment_changed` events.

No new database tables or migration are needed: ownership uses the original
exception table's assigned_to column.
