# Ahoum requirements traceability

The assignment PDF defines the first eight requirement groups and the three bonus groups. The final rows track additional requested engineering work.

| Requirement | Implementation location | API endpoint | Test coverage | Completion status |
| --- | --- | --- | --- | --- |
| Django 4+ and DRF, default User, signup with email/password/role and no username | `UserProfile`, `account_services.register`, signup serializer | POST `/auth/signup` | Valid roles, bad fields, weak password, duplicate casing, concurrent duplicate | Verified |
| Six-digit OTP dispatch, expiry, attempt limit and verified activation | `EmailOTP`, `account_services` | POST `/auth/signup`, `/auth/verify-email` | Leading zeros, failure persistence, expiry, attempts, replay, SMTP recovery, cookie and signed-receipt clients | Verified with Mailpit |
| Email/password JWT login with active and verified checks, access and refresh lifetimes | `auth_views`, settings | POST `/auth/login`, `/auth/refresh` | Invalid credentials, inactive user, rotation and blacklist | Verified |
| Seeker and Facilitator permissions and ownership | `permissions.py`, `views.py`, `enrollment_services.py` | Event and enrollment routes | Unauthorized creation, modification, deletion, cancellation and booking | Verified |
| Event fields, UTC and optional capacity | `Event`, `EventSerializer`, migrations | `/events`, `/events/{id}` | Invalid dates/capacity, unlimited capacity, API CRUD | Verified |
| Enrollment fields, status and active uniqueness | `Enrollment`, partial uniqueness constraint | POST `/events/{id}/enroll`, POST `/enrollments/{id}/cancel` | Duplicate attempts including concurrent requests, full event, cancel and re-enroll | Verified |
| Search, filters, ordering and pagination | `EventFilter`, `EventPagination` | GET `/events` | Combined filters, description/title, invalid bounds/order, envelope | Verified |
| Capacity, upcoming and past enrollments | `enrollment_services`, enrollment list views | POST `/events/{id}/enroll`, GET `/enrollments/upcoming`, GET `/enrollments/past` | 20 seekers for five seats, cancellation/capacity races and time boundary tests | Verified |
| Facilitator CRUD, creator ownership, own event counts | Event views, `OwnedEventSerializer` | `/events`, `/events/{id}`, `/events/my-events` | Ownership, CRUD, seat counts, query count, capacity changes | Verified |
| PostgreSQL migrations and indexes | `events/migrations/` | — | Empty database setup, migration check and integration tests | Verified |
| Required response formats | `events/errors.py`, `events/pagination.py` | API-wide | Error envelope and pagination assertions in Pytest and Newman | Verified |
| README and Postman | `README.md`, `docs/postman/` | Full API | Postman import resources and Newman workflow | Verified |
| Bonus Dockerization | `Dockerfile`, `docker-compose.yml`, `Makefile` | `/health`, `/health/ready` | Compose config/build and six healthy services | Verified locally |
| Bonus one-hour enrollment follow-up and pre-event reminder | `Notification`, `notification_services.py`, `tasks.py`, email template | Internally scheduled | Frozen-time boundaries, worker lifecycle, retries, cancellation, rescheduling and Mailpit delivery | Verified locally |
| Bonus public deployment and base URL | `render.yaml`, `docs/deployment.md` | Live health and API docs | Production settings check passed. No live host available. | Blueprint prepared; live deployment pending |
| Extra OTP resend, account profile and logout | `auth_views`, `account_services` | POST `/auth/resend-otp`, GET `/auth/me`, POST `/auth/logout` | Cooldown, old challenge rejection, masking unknown addresses, token ownership and revocation | Verified |
| Extra cancellation and ongoing/full history | Enrollment services and views | `/enrollments*` | Ownership, active/canceled history, upcoming/ongoing/past | Verified |
| Extra OpenAPI and developer fixtures | Schema endpoints and hooks, management commands | `/api/schema/`, `/api/docs/`, `/api/redoc/` | Schema validation, docs availability, idempotent and dev-only commands | Verified |
| Extra CI, coverage and submission documents | GitHub Actions workflow and project docs | — | Equivalent checks executed locally. Hosted workflow pending repository upload. | Implemented; hosted CI pending |
