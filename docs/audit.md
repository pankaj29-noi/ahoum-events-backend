# Independent backend review

I used the original two pages of assignment requirements and the requested self-review rubric. The baseline was the archived local commit `4ace62d`. Both baseline and revised source ran in isolated Docker Compose projects with separate PostgreSQL volumes, Redis instances and Mailpit inboxes. The HTTP audit used a separate client and inspected database and SMTP outcomes directly.

## Score

| Area | Max | Before | After | Evidence and remaining deductions |
| --- | ---: | ---: | ---: | --- |
| Mandatory functional requirements | 30 | 28 | 30 | Baseline core API passed. Its errors differed between debug and normal routes. Revised API passed the same checks and envelope regressions. |
| Database design and concurrency | 15 | 14 | 14 | PostgreSQL partial uniqueness, per-event locks and concurrency tests are sound. Role versus foreign-key ownership stays an application-level invariant. |
| Authentication and authorization | 15 | 10 | 14 | OTP verification now binds to signup, pending registration is recoverable, and booking permissions and rotation passed. Public signup still exposes registration state through conflicts. |
| Code quality and architecture | 10 | 8 | 9 | Removed an unused URL alias and separated runtime/test dependencies. Per-notification SMTP uses a row lock and still has delivery ambiguity across a crash. |
| Automated testing | 10 | 8 | 10 | Added targeted regressions. A fresh Docker database, independent HTTP flow, and an actual scheduler-to-Mailpit smoke test were checked separately. |
| Docker and deployment | 8 | 5 | 6 | All local services and the production build were checked. Render deployment and public URL remain unverified. |
| Scheduled email reliability | 7 | 4 | 6 | Follow-up, reminder, cancellation, retry, and reschedule paths were checked. SMTP cannot guarantee exactly-once delivery. |
| Documentation and developer experience | 5 | 5 | 5 | README, Postman, OpenAPI, deployment instructions and notes reflect the exercised workflow. |
| **Total** | **100** | **82** | **94** | Local submission is ready. Public deployment remains a bonus gap. |

## Confirmed findings and fixes

| Severity | Location | Expected | Observed on baseline | Fix or verification |
| --- | --- | --- | --- | --- |
| High | [accounts](../events/account_services.py), [auth views](../events/auth_views.py) | The email proof should activate credentials selected by the same signup client. | A separate HTTP client could activate a pending signup using the emailed code. A mailbox owner could inadvertently activate credentials they did not select. | Added a signed HttpOnly signup cookie bound to the pending credentials. Verification and resend require that context. Both PDF request bodies remain unchanged. Separate-client regression passed. |
| Medium | [account services](../events/account_services.py) | A user with a lost signup session should be able to choose their own pending credentials after expiry. | The existing pending email blocked signup indefinitely. Resend always retained the original credentials. | Expired unverified signups can restart under the profile lock. A restart invalidates the previous signup context and code. |
| Low | [account services](../events/account_services.py) | A resend should replace the prior code. | The random draw could repeat the immediately preceding numeric code. | Exclude the previous value on collision. A deterministic regression exercises the collision branch. |
| Medium | [notification worker](../events/tasks.py) | An active booking gets its follow-up one hour after enrollment, even if the event is already over. | The worker canceled the follow-up for an event that ended within the first hour. The baseline probe found a canceled row and zero matching messages. | Follow-ups remain eligible. The message reflects that the event has ended, while late reminders still expire. |
| Medium | [rescheduling](../events/notification_services.py), [worker claims](../events/tasks.py) | Rescheduling invalidates an unused claim without spending a delivery attempt. | Reschedule copied a claimed attempt count into a new pending job. A reschedule on the last claim could cause a sixth attempt. | A single conditional update clears the lease and releases the unused claim. Regression exercises the fifth-attempt boundary. |
| Medium | [notification recipients](../events/tasks.py), [admin](../events/admin.py) | Scheduled email goes to the verified address. | Delivery used the editable Django User email, while verification and login used the profile address. Django admin could change User email separately. | Resolve recipients from the verified profile. The admin displays that User email as read-only for profiled users. |
| Medium | [API parser](../events/parsers.py), [settings](../config/settings/base.py) | The JSON API enforces the documented request limit before parsing or saving. | DRF's stream parser bypassed Django's request-body limit. | The JSON parser bounds the stream read and returns a structured 413. Documented clients send JSON. |
| Low | [API routing](../config/urls.py) | Unknown API paths return the two-field error envelope consistently. | The Docker development API returned Django's HTML 404. | An explicit final route returns JSON in both settings. |
| Low | [profile identity queries](../events/models.py), [account services](../events/account_services.py) | Email lookups should use the existing functional index. | Equality queries on the raw column did not match the indexed lowercase expression. | Reuse the matching expression for signup, OTP and login. |
| Low | [Compose](../docker-compose.yml), [Dockerfile](../Dockerfile), [runtime dependencies](../requirements-runtime.txt) | Parallel checkouts build isolated image tags, and production omits development tooling. | Every clone built the same image tag, and the deploy image installed the entire test and lint stack. | Compose scopes the tag to the project. The default production target installs runtime dependencies only and includes static assets. |
| Low | [Dockerfile](../Dockerfile), [Makefile](../Makefile) | Tests started in the development container must use test settings and simulated email. | The inherited settings environment overrode pytest.ini. The isolated Docker run exposed 415 errors and did not use the test mail settings. | Removed the development image override so pytest selects its configured test module. Make also selects it explicitly. |
| Informational | Routing cleanup | One module owns the application URL configuration. | The unused `events.urls` module merely re-exported the configured routes. | Removed the alias and refreshed API examples, schema and verification instructions. |

## Boundaries

No public repository or hosting endpoint was created in this review. Hosting needs authorization for the configured plans, a repository connection and external SMTP credentials. CI configuration exists, and hosted runs remain unverified. Mail delivery can still be duplicated if SMTP accepts a message just before the worker loses its database transaction. A cancellation cannot recall mail already accepted by SMTP. Signup requires clients to reuse their cookie jar until OTP verification completes.

The defensive design rationale for binding activation to the pending registration is consistent with the recommendation to verify ownership before permitting use of the account. [Microsoft account pre-hijacking research](https://www.microsoft.com/en-us/msrc/blog/2022/05/pre-hijacking-attacks)
