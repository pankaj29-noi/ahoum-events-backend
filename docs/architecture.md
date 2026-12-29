# Architecture and reliability

The `config` package owns settings, queue configuration, process entry points, routes and health probes. The `events` Django app owns one cohesive domain and its migrations. Auth business logic lives in `account_services.py`, enrollment mutations in `enrollment_services.py`, browse queries in `filters.py`, and delivery logic in `tasks.py`. DRF handles serializing the HTTP boundary and dispatching permissions.

Signup prepares a hashed challenge inside the User/profile transaction and sends the clear code only as an in-process callback after commit. A transient SMTP problem leaves the challenge unusable by anyone without its code. A bounded resend replaces it after the cooldown. No OTP or credentials are written to application logs. Redis-backed throttling is approximate under concurrency. Attempt counts and resend limits are enforced under a PostgreSQL profile lock.

Enrollment persists both mail jobs in the same transaction as the booking. Scheduler duplicates are harmless in ordinary operation because workers claim due jobs using `SELECT FOR UPDATE SKIP LOCKED`. The SMTP attempt holds only the notification row lock. Mutations affecting multiple resources acquire the event row before changing notifications. Rescheduled or canceled pending work is invalidated inside the business transaction. Expired claims are recovered with a finite attempt limit. Lease duration exceeds Celery's task time limit. Retry delays are one, two, four and eight minutes for the first four failed sends.

SMTP delivery is at-least-once during crash recovery. SMTP can accept a message just before a worker dies or times out, leaving no reliable local confirmation. Retrying may then deliver a duplicate. A provider with idempotency keys and reconciliation could reduce that failure window. A new cancellation may also follow an email that has already passed its final eligibility check.

Expired refresh records can be routinely removed with `python manage.py flushexpiredtokens`. Monitor failed notification rows and consider a retention policy for expired OTP challenges and historical jobs in a long-running deployment.
