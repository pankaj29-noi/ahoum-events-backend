# Local verification

| Check | Observed result |
| --- | --- |
| Django system check and production deployment check | Passed with zero reported issues using a temporary production secret |
| PostgreSQL 17 | Migrations applied successfully on a clean database and subsequent upgrades applied |
| Migration consistency | No model changes detected |
| Ruff lint and formatting | Passed |
| Pytest | 36 passed, 0 failed on PostgreSQL using independent database connections for concurrent cases |
| Line coverage | 94% for `events` and `config`, excluding generated migrations and framework admin registrations |
| OpenAPI | Generated and validated without schema warnings |
| Render and Postman schemas | Validated against the published Render Blueprint and Postman Collection v2.1 JSON schemas |
| Newman | 36 requests including local Mailpit OTP lookups and 56 assertions, all passed |
| Docker Compose | Configuration and image build passed. Web, PostgreSQL, Redis, worker, Beat and Mailpit reported healthy |
| Scheduled email end-to-end | Both scheduled messages arrived in Mailpit. The smoke test advanced their due timestamps and allowed Beat and the worker to deliver them. Frozen-time tests verify the one-hour boundaries. |

The initial build exposed a static file directory permission error, fixed by assigning the application work directory to the non-root process user. A test run overlapping Compose recreation hit a temporary PostgreSQL shutdown. The completed run used a healthy database.

Render provisioning, live SMTP delivery and hosted GitHub Actions execution remain pending. The public delivery URL is unavailable.
