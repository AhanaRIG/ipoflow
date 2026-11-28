# Architecture notes

## Request flow

```mermaid
flowchart LR
  C[Investor] -->|POST /applications + Idempotency-Key| API[FastAPI]
  API -->|1 transaction: application + audit + outbox| DB[(PostgreSQL)]
  PUB[Outbox publisher] -->|reads unpublished rows| DB
  PUB -->|send| Q[[SQS queue]]
  Q -->|receive| W[Mandate worker]
  Q -.->|after 5 failed receives| DLQ[[Dead-letter queue]]
  W -->|ACCEPTED to MANDATE_PENDING| DB
  W --> P[Simulated provider]
  P -->|signed callback, may repeat or arrive late| API
  REC[Reconciliation job] -->|expire stale mandates| DB
```

## State machine

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> VALIDATING
  VALIDATING --> ACCEPTED
  VALIDATING --> REJECTED
  ACCEPTED --> MANDATE_PENDING
  MANDATE_PENDING --> MANDATE_APPROVED
  MANDATE_PENDING --> MANDATE_FAILED
  MANDATE_PENDING --> MANDATE_EXPIRED
  MANDATE_APPROVED --> CLOSED
  MANDATE_FAILED --> CLOSED
  MANDATE_EXPIRED --> CLOSED
```

## Failure scenarios and where each is handled

| Scenario | Handling | Code / test |
|---|---|---|
| Client retries the same submit | `Idempotency-Key` + unique `(investor_id, idempotency_key)`; same body replays the original, different body gives 409 | `services/applications.py`, `test_applications.py` |
| Two active applications for one investor and IPO | rule check plus unique `active_dedupe_key` (NULL when rejected) | same |
| DB commit succeeds but queue publish fails | transactional outbox, publisher retries later | `worker/outbox_publisher.py` |
| Publisher crashes after send, before commit | event sent twice; the consumer is idempotent | `test_duplicate_message_delivery_is_harmless` |
| Worker receives a message twice | status check under row lock + unique `mandates.application_id` | `services/lifecycle.py` |
| Worker keeps failing | message not deleted, retried, then moved to DLQ by the redrive policy | `worker/mandate_worker.py`, `queueing.py` |
| Provider callback repeated | unique `provider_event_id` | `test_callback_approves_and_duplicates_are_ignored` |
| Callback forged | HMAC signature over the raw body | `security.py` |
| Callback arrives after expiry | state machine refuses; recorded as "ignored" | `test_late_callback_after_expiry_cannot_flip_state` |
| Callback lost | reconciliation expires old `MANDATE_PENDING` rows | `test_reconciliation_expires_stale_mandates` |
| Two writers update the same row | row locks plus optimistic `version` column | `models.py` |
| IPO closes with work in flight | close is idempotent; pending work finishes and a second close sweeps it | `test_closing_an_ipo_is_idempotent` |

## Known limitations (write these in your final report too)

- Tests use SQLite, which ignores row locks; concurrency behaviour is not proven until you test it on Postgres.
- Amounts are plain integers in rupees; a real system would use a money type and handle refunds.
- The provider simulator lives inside the worker process; a real provider is an external system.
- Passwords use PBKDF2 from the standard library to avoid extra dependencies; Argon2 or bcrypt is the usual production choice.
- JWT secret, admin key and webhook secret come from environment variables; on AWS use Secrets Manager.
- Multi-AZ, backups and recovery objectives are described in the blueprint but not implemented here.
