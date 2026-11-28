# Runbooks (first drafts, refine after you have seen real failures)

## Queue backlog is growing
1. Check `GET /admin/stats` (`outbox_unpublished`) and the queue depth / oldest-message age.
2. Publisher down? Restart it. Rows stay in the outbox, so nothing is lost.
3. Worker slow or down? Check its logs for repeated exceptions; scale workers only if the database
   has spare connections (more workers means more DB load).
4. Backlog persists: slow down new submissions (admission control) instead of adding workers blindly.

## Messages in the dead-letter queue
1. Read a few messages and the matching worker log lines; find the root cause first.
2. Fix the bug or the data. Processing is idempotent, so replaying a message is safe.
3. Redrive from the DLQ back to the main queue (console "start DLQ redrive", or a small script).

## Applications stuck in MANDATE_PENDING
1. `POST /admin/reconcile` (or run `python -m app.worker.reconcile`). Entries older than the TTL become MANDATE_EXPIRED.
2. If many expire at once, the provider or the callback path is broken; check the signature secret
   and the callback URL.

## Database saturation
1. Look at connections, CPU and slow queries. Compare `pool_size + max_overflow` times the number
   of API tasks against the instance connection limit.
2. Mitigate: reduce workers or API tasks, then fix queries or indexes, then size the instance up.

## Rollback a bad deployment
1. Redeploy the previous image tag. Migrations should be backward compatible (add columns first,
   remove them in a later release).
