# IPOFlow

An **educational simulation** of IPO application and payment-mandate processing, built to
practise backend correctness (idempotency, outbox, retries, reconciliation) and AWS operations.
It is not a real exchange, broker or bank: no real money, UPI or IPO application is involved.

**Stack:** Python 3.12 · FastAPI · SQLAlchemy 2.0 · Alembic · PostgreSQL · SQS (ElasticMQ locally) ·
Docker Compose · pytest · GitHub Actions · Locust · Terraform (starter)

## Live API Documentation

- [Swagger UI – Explore API Endpoints](http://ipoflow-dev-395074011.ap-south-1.elb.amazonaws.com/docs)
  
## What it does

```
Investor ──POST /applications──► FastAPI ──► PostgreSQL (application + audit + outbox, ONE transaction)
                                                   │
                                      outbox publisher ──► SQS ──► mandate worker
                                                                        │
                       simulated provider ◄────── creates mandate ──────┘
                              │ signed callback (may be late / duplicated / failed)
                              ▼
                  POST /provider/callback ──► state update      reconciliation job fixes the leftovers
```

Application states: `RECEIVED → VALIDATING → ACCEPTED | REJECTED`, then
`ACCEPTED → MANDATE_PENDING → MANDATE_APPROVED | MANDATE_FAILED | MANDATE_EXPIRED → CLOSED`.
Every transition is validated by `app/state_machine.py` and written to the audit log.

## Install these first

| Software | Why | Notes |
|---|---|---|
| Git + a GitHub account | version control, CI | |
| Python 3.12 | run the app and tests | check with `python --version` |
| Docker Desktop | Postgres, queue, app containers | Windows: enable WSL 2 when asked. Linux: Docker Engine + Compose plugin |
| VS Code | editor | extensions: Python, Docker, Ruff, HashiCorp Terraform |
| Postman *or* just the built-in `/docs` page | call the API | optional |
| DBeaver *or* pgAdmin | look inside Postgres | optional |
| `make` | shortcuts | optional, every command is also written out below |

Install later, when you reach AWS: **AWS CLI v2** and **Terraform**.
For load testing: `pip install locust` (already in `requirements-dev.txt`).

## Run everything with Docker

```bash
docker compose up --build
```

- API + interactive docs: http://localhost:8000/docs
- Queue UI (ElasticMQ): http://localhost:9325
- Postgres: `localhost:5432`, user/password/db all `ipoflow`

In a second terminal:

```bash
# 1. create an IPO (admin)
python scripts/seed_ipo.py            # prints the IPO, copy its "id"

# 2. register and log in
curl -X POST localhost:8000/auth/register -H "Content-Type: application/json" \
  -d '{"email":"me@example.com","full_name":"Me","password":"Passw0rd!123"}'
curl -X POST localhost:8000/auth/login -H "Content-Type: application/json" \
  -d '{"email":"me@example.com","password":"Passw0rd!123"}'      # copy access_token

# 3. apply (the Idempotency-Key header is required)
curl -X POST localhost:8000/applications \
  -H "Authorization: Bearer <TOKEN>" -H "Idempotency-Key: demo-1" -H "Content-Type: application/json" \
  -d '{"ipo_id":"<IPO_ID>","lots":1,"bid_price":100,"upi_id":"me@okbank"}'

# 4. send the SAME request again: you get 200 and the same application, not a duplicate

# 5. watch it move on its own (ACCEPTED -> MANDATE_PENDING -> MANDATE_APPROVED/FAILED/EXPIRED)
curl localhost:8000/applications/<APPLICATION_ID> -H "Authorization: Bearer <TOKEN>"
curl localhost:8000/admin/applications/<APPLICATION_ID>/audit -H "X-Admin-Key: dev-admin-key"
curl localhost:8000/admin/stats -H "X-Admin-Key: dev-admin-key"
```

(On Windows PowerShell, use Git Bash or WSL for the `curl` lines, or use the `/docs` page.)

## Run the tests (no Docker needed)

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest -q
ruff check .
```

Tests use in-memory SQLite and an in-memory queue, so they run in seconds.
Before trusting anything about locking or concurrency, also run against Postgres (see "Next steps").

## Load testing

```bash
locust -f loadtest/locustfile.py --host http://localhost:8000
```

Open http://localhost:8089. Start with 10 users, then 100, then 1,000. Record requests/second,
P95/P99 latency and error rate from the Locust report, plus `/admin/stats`. Concurrent users and
requests per second are different numbers; report both. Do not claim a scale you did not measure.

## Project layout

```
app/
  main.py            FastAPI app, /health and /ready
  routers/           auth, ipos, applications, provider (webhook), admin
  services/          applications.py (submit + idempotency), lifecycle.py (mandate, callbacks,
                     reconciliation, close IPO)
  state_machine.py   allowed transitions + audit trail
  worker/            outbox_publisher, mandate_worker, reconcile
  provider/          simulated payment provider (fails / expires / duplicates on purpose)
  queueing.py        MemoryQueue (tests) and SqsQueue (ElasticMQ or AWS)
migrations/          Alembic
tests/               pytest
loadtest/            Locust
infra/terraform/     SQS + DLQ, ECR, budget alert (starter)
docs/                architecture notes and runbooks
```

## Honest status

Done: the application, all the correctness patterns listed in `docs/architecture.md`, tests, Docker
Compose, CI.

Not done yet (your next tasks): AWS deployment (VPC, ALB, ECS or EC2, RDS), Terraform beyond the
starter, deploy pipeline, CloudWatch dashboards and alarms, measured load-test results, a
concurrency test against Postgres. Only add them to your resume after you have really built them.
