# Architecture and reliability

The `config` package owns settings, queue configuration, process entry points, routes and health probes. The `events` Django app owns one cohesive domain and its migrations. Auth business logic lives in `account_services.py`, enrollment mutations in `enrollment_services.py`, browse queries in `filters.py`, and delivery logic in `tasks.py`. DRF handles serializing the HTTP boundary and dispatching permissions.

Signup prepares a hashed challenge inside the User/profile transaction and sends the clear code only as an in-process callback after commit. A transient SMTP problem leaves the challenge unusable by anyone without its code. Verification and resend require the signed signup cookie or the portable signed receipt. A bounded resend replaces the code after the cooldown. An expired pending registration can be restarted, which replaces the pending password and invalidates the previous registration cookie. No OTP or credentials are written to application logs. Redis-backed throttling is approximate under concurrency. Attempt counts and resend limits are enforced under a PostgreSQL profile lock.

Enrollment persists both mail jobs in the same transaction as the booking. Scheduler duplicates are harmless in ordinary operation because workers claim due jobs using `SELECT FOR UPDATE SKIP LOCKED`. The SMTP attempt holds only the notification row lock. Mutations affecting multiple resources acquire the event row before changing notifications. Rescheduled or canceled pending work is invalidated inside the business transaction. Expired claims are recovered with a finite attempt limit. Lease duration exceeds Celery's task time limit. Retry delays are one, two, four and eight minutes for the first four failed sends.

SMTP delivery is at-least-once during crash recovery. SMTP can accept a message just before a worker dies or times out, leaving no reliable local confirmation. Retrying may then deliver a duplicate. A provider with idempotency keys and reconciliation could reduce that failure window. A new cancellation may also follow an email that has already passed its final eligibility check.

Expired refresh records can be routinely removed with `python manage.py flushexpiredtokens`. Monitor failed notification rows and consider a retention policy for expired OTP challenges and historical jobs in a long-running deployment.

## Request and notification flows

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant DB as PostgreSQL
    participant Mail as SMTP
    Client->>API: POST /auth/signup
    API->>DB: Create inactive User, profile and OTP hash
    DB-->>API: Commit
    API->>Mail: Send six-digit code
    API-->>Client: 201
    Client->>API: POST /auth/verify-email
    API->>DB: Lock profile and verify challenge
    API->>DB: Consume challenge and activate User
    Client->>API: POST /auth/login
    API-->>Client: Access and refresh tokens
```

```mermaid
sequenceDiagram
    participant A as Seeker A
    participant B as Seeker B
    participant API
    participant DB as PostgreSQL
    A->>API: Enroll for final seat
    API->>DB: Lock event and count active enrollments
    B->>API: Enroll in same event
    API->>DB: Second transaction waits for event lock
    API->>DB: Insert enrollment and two jobs, then commit
    API-->>A: 201
    DB-->>API: Second transaction acquires event lock
    API->>DB: Recount shows zero available seats
    API-->>B: 409 event_full
```

```mermaid
flowchart TD
    E[Booking commits with two durable notifications] --> T[Beat schedules a scan each minute]
    T --> C[Worker claims due jobs using skip-locked row locks]
    C --> V{Enrollment and timing still eligible?}
    V -->|No| X[Mark canceled]
    V -->|Yes| S[Deliver plain text and HTML via SMTP]
    S -->|Accepted| D[Mark sent]
    S -->|Error| R[Retry with backoff up to five attempts]
    C -->|Expired lease| R
```
