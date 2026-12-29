# Ahoum Events Platform

A Django REST API for event discovery, facilitator-owned events, and concurrency-safe seeker enrollment. PostgreSQL enforces registration and booking invariants. Celery Beat and Redis trigger processing of reminders and follow-ups persisted in PostgreSQL.

## Quick start

Requires Docker Desktop or Docker Engine with Compose.

```bash
cp .env.example .env
docker compose up --build -d --wait
docker compose exec web pytest -q
```

- [Swagger UI](http://127.0.0.1:8000/api/docs/) and [ReDoc](http://127.0.0.1:8000/api/redoc/)
- [OpenAPI schema](http://127.0.0.1:8000/api/schema/) and [readiness](http://127.0.0.1:8000/health/ready)
- [Mailpit inbox](http://127.0.0.1:58025) for OTPs and scheduled mail
- [Admin](http://127.0.0.1:8000/admin/) after `docker compose exec web python manage.py createsuperuser`

The web container applies migrations before serving requests. Compose builds the development target with test tools. The default Docker build target is the runtime-only production image. Workers wait for readiness. The admin lets staff inspect profiles, events, enrollments, and notifications. Domain mutations go through the API or documented management commands.

## Review the assignment

| Mandatory | Implementation |
| --- | --- |
| Email signup, OTP verification, login, rotating JWT | Django default User, unique normalized profile email, and separate OTP challenges |
| Role-based authorization and ownership | DRF role permissions, object permissions and scoped enrollment queries |
| UTC events, search and pagination | Venue and language filters, title/description search, validated date bounds, allowlisted ordering |
| Enrollment uniqueness and capacity | PostgreSQL event locks and conditional uniqueness, plus preserved cancellation history |
| Facilitator event CRUD and counts | Creator-only mutation and filtered counts |
| Migrations, API errors, Postman and setup documentation | Versioned migrations, consistent error envelope, schema export and locally verified collection |

| Bonus | Implementation |
| --- | --- |
| Docker | Gunicorn, PostgreSQL, Redis, Mailpit, Celery worker and Beat |
| One-hour enrollment follow-up and event reminder | Durable scheduling, retries, lease recovery and HTML with plain-text alternatives |
| Deployment | Render Blueprint and runbook. Public deployment requires hosting and SMTP credentials and approval for paid plans. |

See the [traceability matrix](REQUIREMENTS.md), [submission notes](SUBMISSION.md), and [deployment guide](docs/deployment.md). See [verification details](docs/verification.md) and the [independent audit](docs/audit.md) for the latest results.

## Architecture

Python 3.12, Django 5.2 LTS, Django REST Framework, SimpleJWT, django-filter, drf-spectacular, PostgreSQL, psycopg, Redis, Celery, Gunicorn and WhiteNoise. Runtime and test dependencies are pinned.

```mermaid
flowchart LR
    C[API client] --> W[Gunicorn and Django REST Framework]
    W --> P[(PostgreSQL)]
    W --> R[(Redis)]
    B[Celery Beat] --> R
    R --> K[Celery worker]
    K --> P
    W --> S[SMTP or Mailpit]
    K --> S
```

```mermaid
erDiagram
    USER ||--o| USER_PROFILE : has
    USER ||--o{ EMAIL_OTP : verifies
    USER ||--o{ EVENT : creates
    USER ||--o{ ENROLLMENT : books
    EVENT ||--o{ ENROLLMENT : contains
    ENROLLMENT ||--o{ NOTIFICATION : schedules
```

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

## Native development

Start PostgreSQL, Redis, and Mailpit with the sample port settings or update `.env` to point to locally installed services. The database account needs permission to create a test database.

```bash
cp .env.example .env
docker compose up -d postgres redis mailpit  # Optional if already running independently
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py runserver
```

In separate terminals with the virtualenv activated:

```bash
celery -A config.celery worker --loglevel=INFO
celery -A config.celery beat --loglevel=INFO
```

| Variables | Purpose |
| --- | --- |
| `DATABASE_URL`, `REDIS_URL` | PostgreSQL and Redis configuration. PostgreSQL is required for development, tests and production. |
| `DJANGO_SETTINGS_MODULE`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` | Settings selection, signing secret and accepted hostnames. Production requires a private random key. |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` | SMTP connection and sender. Local Compose substitutes Mailpit. |
| `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS`, `OTP_RESENDS_PER_HOUR` | Defaults are 15 minutes, seven days, and five resends per rolling hour. |
| `WEB_PORT`, `POSTGRES_PORT`, `REDIS_PORT`, `MAILPIT_SMTP_PORT`, `MAILPIT_UI_PORT` | Local mapped ports. If a port is occupied, also update the corresponding native service URL or Postman environment. |

## API and Postman

All business endpoints are slashless. Protected calls use `Authorization: Bearer <access>`. List responses contain `count`, `next`, `previous` and `results`. Errors contain `detail` and `code`.

| Method and path | Access | Action |
| --- | --- | --- |
| POST `/auth/signup`, `/auth/verify-email`, `/auth/resend-otp` | Public | Register or verify by six-digit OTP |
| POST `/auth/login`, `/auth/refresh` | Public | Issue or rotate credentials |
| GET `/auth/me`, POST `/auth/logout` | Verified user | Read profile, blacklist refresh token |
| GET `/events`, `/events/{id}` | Verified user | Browse or inspect events |
| POST `/events` | Facilitator | Create event |
| PUT, PATCH, DELETE `/events/{id}` | Event creator | Change or remove a future event |
| GET `/events/my-events` | Facilitator | List owned events with active counts and available seats |
| POST `/events/{id}/enroll` | Seeker | Reserve a seat before the event starts |
| POST `/enrollments/{id}/cancel` | Enrollment owner | Cancel future enrollment |
| GET `/enrollments`, `/enrollments/upcoming`, `/enrollments/ongoing`, `/enrollments/past` | Seeker | List own history or active time segments |

Import the [collection](docs/postman/Ahoum-Events.postman_collection.json) and the [local environment](docs/postman/Ahoum-Local.postman_environment.json). Set distinct new emails each run. Retrieve each OTP in Mailpit and enter it into the environment, or set `local_mailpit=true` to retrieve it automatically during a local run. Keep the Postman cookie jar enabled and use the same base URL for signup and verification. Signup sets a signed HttpOnly cookie that binds the OTP to the initiating client. Tokens, future event dates and IDs are stored by collection scripts. The last request removes the demo event. For deployed use choose the [production environment](docs/postman/Ahoum-Production.postman_environment.json) and enter the verified host.

```bash
curl -s -c signup.cookies http://127.0.0.1:8000/auth/signup \
  -H 'Content-Type: application/json' \
  -d '{"email":"seeker@example.net","password":"Local-example-9312!","role":"Seeker"}'
curl -s -b signup.cookies http://127.0.0.1:8000/auth/verify-email \
  -H 'Content-Type: application/json' \
  -d '{"email":"seeker@example.net","otp":"REPLACE_WITH_MAILPIT_OTP"}'
curl -s 'http://127.0.0.1:8000/events?q=meditation&language=English&page_size=10' \
  -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

See [API examples](docs/api-examples.md) for a complete manual flow.

## Demo and developer checks

```bash
make seed
make check
make test
make coverage
make lint
```

Demo users are `facilitator1@demo.example` through `facilitator2@demo.example` and `seeker1@demo.example` through `seeker5@demo.example`. The local password is `Ahoum-Demo-Local-482!`. Demo creation requires development settings. For a fresh API enrollment, run `docker compose exec web python manage.py demo_due_emails ENROLLMENT_ID` to make both pending jobs available to the worker immediately. Freezegun-based tests separately verify actual scheduling boundaries.

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py spectacular --file docs/openapi.yaml --validate --fail-on-warn
ruff check .
ruff format --check .
pytest --cov=events --cov=config --cov-report=term-missing --cov-report=html
```

## Design and limitations

- Django's default User preserves supported authentication and password handling. UUID usernames satisfy its internal uniqueness requirement. Profiles enforce case-insensitive email uniqueness in PostgreSQL and signup stores the same normalized value on User. Profile and OTP mutations use database transactions.
- OTPs last five minutes and permit five failed attempts. Resend applies a one-minute cooldown and hourly account limit. SMTP follows successful signup commit. A failed OTP dispatch leaves the account recoverable with resend from the same signup client. If the signup cookie is lost, restart signup after the five-minute code expires. Login uses generic errors. Logout revokes the supplied refresh token. Existing access tokens remain usable until expiry unless the account becomes ineligible.
- Event search sorts future, ongoing, then ended by default with start time and ID as stable tie-breakers. Explicit ordering is global. Date bounds are inclusive, and location/language are case-insensitive exact matches. Capacity is positive or null. Null seats indicate unlimited capacity. New events must start in the future. Started events cannot be edited, deleted, enrolled in or canceled.
- Upcoming is strictly before start, ongoing is inclusive at start and exclusive at end, and past includes the end instant. Canceled enrollments appear in history. Re-enrollment creates a new lifecycle. Deleting a future event cascades to its bookings and notifications.
- All seat mutations lock the Event row first. A database constraint prevents duplicate active bookings, and filtered counts exclude canceled bookings. Contention is isolated per event. See [database design](docs/database.md).
- Late enrollment makes the reminder due immediately if the event has yet to start. A delayed reminder is discarded at start. An active enrollment still receives its one-hour follow-up if the event has already ended. Future rescheduling moves unsent reminders. Sent reminders stay sent. A worker crash after SMTP acceptance and before the sent update can cause duplicate delivery. A cancellation that races an SMTP send already in progress may reach the recipient. See [architecture notes](docs/architecture.md).
- Redis supports tasks and shared API throttles. PostgreSQL remains the authority for seats and pending jobs. Public hosting, CI workflow execution and external SMTP are independent of local verification. See [deployment](docs/deployment.md).

If readiness fails, run `docker compose ps` and `docker compose logs web postgres redis`. If no mail arrives, inspect Mailpit and `docker compose logs web celery_worker celery_beat`. If native tests report a connection error, check the PostgreSQL port in `DATABASE_URL` and whether the database role can create test databases.
