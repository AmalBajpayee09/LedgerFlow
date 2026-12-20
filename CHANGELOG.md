# Changelog

## LedgerFlow 1.1.0

### Added
- An organization-scoped exception work queue with pagination, assignment
  filters, breach filtering, active/overdue/unassigned counts, and UTC deadlines.
- SLA targets of 24 hours (high), 72 hours (medium), and 168 hours (low) from
  actual case opening time. A deadline is breached at or after its exact instant.
- Case ownership: investigators can claim unassigned cases and release their
  own; reviewers and administrators can reassign active cases to eligible
  investigators in their organization. Auditors can read the queue but not assign.
- Audited ownership changes with PostgreSQL row locking and idempotent
  repeated assignments, using the existing assigned_to field.
- Work queue UI with live API data, role-aware actions, and polling.
- Eleven dependency-free policy tests, API regression scenarios, and a
  Playwright journey extension.

### Changed
- Product branding and local API metadata, database defaults, demo identities,
  Airflow environment variables and task module, dbt source/profile names,
  Docker configuration, CI, package metadata and documentation.
- Frontend log-in and log-out clear cached query results to avoid reusing data
  from a prior session.
- Docker's demo ports bind to local loopback; frontend dependencies install
  using the checked-in lockfile.

### Validation
- **43 selected domain/regression tests passed** including the eleven new
  workflow policy tests, inherited money and matching logic, data generation,
  and DAG syntax checks.
- Python syntax and JSON/YAML structural checks passed.
- Full API suite, database migrations, frontend build and Playwright are
  included for CI but not executed here. SQLAlchemy and other required pinned
  packages were unavailable from the current package sources; the frontend
  lockfile dependencies were not available offline. No claim of production
  readiness or successful public deployment is made.
