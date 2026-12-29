# Local verification

| Check | Observed result |
| --- | --- |
| Django system check and production deployment check | Passed with zero reported issues using a temporary production secret |
| PostgreSQL 17 | Migrations applied successfully on a clean database and subsequent upgrades applied |
| Migration consistency | No model changes detected |
| Ruff lint and formatting | Passed |
| Pytest | 44 passed, 0 failed on PostgreSQL using independent database connections for concurrent cases |
| Line coverage | 95% for `events` and `config`, excluding generated migrations and framework admin registrations |
| OpenAPI | Generated and validated without schema warnings |
| Render and Postman schemas | Validated against the published Render Blueprint and Postman Collection v2.1 JSON schemas |
| Newman | 36 requests including local Mailpit OTP lookups and 56 assertions, all passed |
| Docker Compose | Rebuilt from clean migrations, all six services healthy, and 44 tests passed inside the development image |
| Production image | Built separately, passed Django deployment checks, contained static assets, and omitted pytest |
| Email index | PostgreSQL EXPLAIN with sequential scans disabled confirmed the normalized lookup can use the functional unique index |
| Scheduled email end-to-end | Both scheduled messages arrived in Mailpit. The smoke test advanced their due timestamps and allowed Beat and the worker to deliver them. Frozen-time tests verify the one-hour boundaries. |

The audit independently observed a cross-client verification weakness, an early-ended event losing its follow-up, and a development-only HTML 404 in the baseline. The revised suite exercises each regression. The fresh Compose database had zero profiles, events and enrollments after migration and before the HTTP checks.

Render provisioning, live SMTP delivery and hosted GitHub Actions execution remain pending. The public delivery URL is unavailable.
