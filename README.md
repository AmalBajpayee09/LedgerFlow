# LedgerFlow – FinancialWorkflow Automation

LedgerFlow is a financial workflow automation and reconciliation platform for
finance operations and revenue-assurance teams. It brings invoices, payments,
settlements and bank transactions into a traceable workflow, identifies
discrepancies, prioritizes exceptions and generates internal financial reports.

> Portfolio development prototype using synthetic data. Adapted from RegLedger
> under the MIT license. Original source credit: [ATTRIBUTION.md](ATTRIBUTION.md).
> Not intended for live payments or certified regulatory submissions.

## Architecture

```mermaid
flowchart TD
    A[Financial source files] --> B[Ingestion and validation]
    B --> C[(PostgreSQL)]
    C --> D[Reconciliation and exposure engine]
    D --> E[Exception cases]
    E --> F[SLA work queue and assignment]
    F --> G[Audited investigation]
    C --> H[dbt analytical warehouse]
    D --> I[Reporting and exports]
    E --> I
    J[Airflow optional] --> K[FastAPI]
    K --> C
    K --> D
    K --> F
    K --> I
    L[React operations dashboard] --> K
```

The backend is a modular FastAPI application, not a distributed payment gateway.
Financial calculations use Decimal; PostgreSQL stores canonical financial rows,
reconciliation decisions, investigation history and audit records.

## Core capabilities

| Module | Capability |
| --- | --- |
| Ingestion | CSV upload, field mapping, validation, quarantine and idempotent replay |
| Reconciliation | Invoice-payment, payment-settlement, settlement-bank and balance matching |
| Revenue assurance | Classify timing, fees, refunds, duplicates and potential exposure |
| Exception workflow | SLA triage, case claiming, ownership reassignment and audit trail |
| Reporting | Internal CSV, XLSX and PDF reports with control totals and approvals |
| Migration | Dry run, mapping, duplicate checks, control totals and rollback |
| Warehouse | dbt staging, marts and allowlisted previews |
| Orchestration | Optional Airflow ingestion, reconciliation and reporting DAGs |
| Security | JWT authentication, hashed passwords, role permissions and audit events |

## New in LedgerFlow 1.1

### SLA-based exception work queue

The **Work queue** page lists current and active cases, prioritizing overdue
items by severity and age. Its active, breached and unassigned counts are
calculated from the backend.

- High severity: 24 hours
- Medium severity: 72 hours
- Low severity: 7 days

Deadlines are UTC operational targets from case opening, independent of the
synthetic business date. Filters include All, Assigned to me, Unassigned and
Breached only. Results are paginated and refreshed periodically. A breach does
not mean money has been lost.

### Audited case assignment

Analysts can claim free cases and release their own. Reviewers and administrators
can reassign to an eligible investigator within their organization. Auditors have
read-only access. Assignment changes use an existing database field, a
PostgreSQL row lock and an audit event; repeated identical requests are
idempotent. The UI displays role-appropriate actions.

See [work queue details](docs/WORK_QUEUE.md) and [change log](CHANGELOG.md).

## Technology stack

**Backend:** Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL,
Pandas, PyJWT, OpenPyXL, ReportLab.

**Frontend:** React, TypeScript, Vite, Tailwind CSS, TanStack Query and Table,
Recharts.

**Data and operations:** dbt, Airflow, Docker Compose, pytest, Playwright and
GitHub Actions.

## Quick start

### Docker (recommended for local demo)

Install Docker Desktop or Docker Engine with Compose. From the extracted
`LedgerFlow` repository root:

```bash
docker compose up --build
```

This starts PostgreSQL, runs migrations and the synthetic-data seed, starts the
API and serves the frontend. The initial 10,000-payment seed may take time.

| Service | Local URL |
| --- | --- |
| Frontend | http://localhost:5173 |
| API docs (Swagger) | http://localhost:8000/docs |
| API health | http://localhost:8000/api/v1/health |
| PostgreSQL | localhost:5435 |

Demo ports are bound to localhost. To stop containers without deleting the database:

```bash
docker compose down
```

### Demo accounts

All accounts, transactions, passwords and reports are synthetic local demo data.

| Email | Password | Role |
| --- | --- | --- |
| analyst@ledgerflow.demo | DemoAnalyst#2026 | Finance analyst |
| reviewer@ledgerflow.demo | DemoReviewer#2026 | Reviewer |
| auditor@ledgerflow.demo | DemoAuditor#2026 | Read-only auditor |
| admin@ledgerflow.demo | DemoAdmin#2026 | Administrator |

### Run manually (Windows PowerShell)

```powershell
docker compose up -d postgres
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DATABASE_URL = "postgresql+psycopg://ledgerflow:ledgerflow@localhost:5435/ledgerflow"
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Open a second terminal from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

### Linux/macOS

```bash
docker compose up -d postgres
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
export DATABASE_URL=postgresql+psycopg://ledgerflow:ledgerflow@localhost:5435/ledgerflow
.venv/bin/alembic upgrade head
.venv/bin/python -m app.seed
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
# In a second terminal at the repository root:
cd frontend && npm ci && npm run dev
```

The frontend uses relative API requests and the Vite development proxy. Set
`VITE_PROXY_TARGET` if the backend is located elsewhere.

## API usage

The API is versioned under `/api/v1`. Sign in through Swagger or send a POST
to `/api/v1/auth/login` with a demo email and password to get a bearer token.
With that token:

```bash
curl -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/api/v1/work-queue?assignment=unassigned&overdue_only=false&page_size=25"
```

Claim or release a current exception using
`PUT /api/v1/exceptions/{exception_id}/assignment`. For example, a reviewer can
send the eligible investigator's ID:

```json
{"assignee_id":"USER_ID_FROM_ASSIGNEES_ENDPOINT","reason":"Review settlement exception"}
```

Set assignee_id to null to release it. The API also exposes reconciliation runs,
case evidence, report exports, migration jobs and audit events.

## Sample data and workflow

The synthetic generator is deterministic for its seed and payment count. It
creates balanced invoice, payment, settlement and bank records plus named
exception scenarios such as missing settlement, partial payment, excess fee,
missing bank credit and combined payouts. GBP, USD and EUR remain separate.

Try this journey:

1. Sign in as analyst and view Overview.
2. Import `data/samples/payments.csv` in dry-run mode.
3. Run reconciliation.
4. Inspect revenue-assurance evidence and claim an exception in Work queue.
5. Generate a report and review its control totals.
6. Sign in as reviewer to approve a report or reassign an investigator.
7. Inspect Audit trail.

## Tests and validation

```bash
cd backend
python -m pip install -r requirements.txt
python -m pytest
cd ../frontend
npm ci
npm run build
npm run e2e
```

To run the new workflow policy tests without external dependencies:

```bash
cd backend
python -m unittest discover -s tests -p test_work_queue.py -v
```

**Current adaptation validation:** 43 selected tests passed, covering money
rounding, reconciliation, synthetic data, DAG syntax and the eleven new SLA and
ownership policy tests. Full API integration, PostgreSQL migrations, frontend
build and Playwright were not run in the adaptation environment due to unavailable
dependencies or Docker. The GitHub Actions workflow includes these checks.

## Project layout

```text
LedgerFlow/
├── backend/                  FastAPI, financial domain, migrations, tests
├── frontend/                 React/TypeScript dashboard
├── warehouse/                dbt staging and analytical marts
├── airflow/                  Optional orchestration DAGs
├── data/samples/             Synthetic source files
├── docs/                     Financial assumptions, architecture, work queue
├── scripts/                  Local development helpers
├── .github/workflows/        CI
├── docker-compose.yml
├── ATTRIBUTION.md
├── CHANGELOG.md
└── LICENSE
```

## Configuration and deployment notes

The included Compose configuration and default credentials are for local demo
use. Change secrets, disable or replace demo account seeding, restrict database
access and configure HTTPS before any public deployment. Run the complete
test suite and verify role restrictions on the target infrastructure. The
standalone frontend Vite dev server is not a production hosting configuration.

Airflow is optional and can be started with the orchestration profile. dbt
uses PostgreSQL's public schema. See [operations](docs/OPERATIONS.md).

## Known limitations

- A mismatch between the original seeded dashboard and revenue-assurance
  exposure totals is documented in [FAILURES.md](FAILURES.md); this adaptation
  does not change the financial engine or resolve that discrepancy.
- Retention requires its configured enforcement job; it does not automatically
  purge data on its own.
- The SLA targets are illustrative; real business hours and escalation rules
  would need separate requirements.
- PostgreSQL's row lock is not exercised by the SQLite fixture. Concurrent
  ownership changes must be tested in a real PostgreSQL deployment.
- Real financial data, production load and regulatory submission requirements
  have not been validated.
- Existing installations of RegLedger are not upgraded in place by these
  renamed example settings. Use a fresh LedgerFlow demo database.

## License and attribution

MIT — see [LICENSE](LICENSE). The original source copyright notice is retained;
see [ATTRIBUTION.md](ATTRIBUTION.md) for upstream details and
[CHANGELOG.md](CHANGELOG.md) for modifications.
