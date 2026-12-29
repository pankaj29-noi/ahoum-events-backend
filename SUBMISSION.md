# Ahoum Events Platform

**Status:** Ready for repository handoff and local review. The Render configuration is ready for an authorized deploy. A public base URL is pending.

| Requirement | Result |
| --- | --- |
| Mandatory auth and permissions | Verified email signup and OTP lifecycle, rotating JWTs, Seeker/Facilitator permissions, and event ownership |
| Mandatory events and enrollments | Verified event CRUD, search, filtered pagination, facilitator counts, past/upcoming enrollment, and PostgreSQL capacity/uniqueness |
| Mandatory migrations and documentation | Included versioned migrations, README, OpenAPI and a passing Postman collection |
| Bonus Docker | Verified from a fresh clone with a newly migrated database |
| Bonus scheduled email | Verified follow-up and reminder through Beat, Redis, worker, and Mailpit |
| Bonus public deployment | Blueprint validated and production image rehearsed locally. Live HTTPS, external SMTP and a public URL await provisioning. |

## Verify locally

```bash
cp .env.example .env
docker compose up --build
```

- [Local Swagger](http://127.0.0.1:8000/api/docs/) and [Mailpit](http://127.0.0.1:58025)
- [Postman collection](docs/postman/Ahoum-Events.postman_collection.json) and [OpenAPI export](docs/openapi.yaml)
- [Reviewer steps](README.md#reviewer-walkthrough), [OTP contract](docs/otp-contract.md), and [requirements traceability](REQUIREMENTS.md)

The final PostgreSQL suite passed **45 tests** with **95% line coverage**. Newman passed **58 assertions**. A Chrome run exercised the Swagger forms and used the signup cookie. An independent client completed the same verification with the portable receipt. See [verification evidence](docs/verification.md).

## Remaining manual actions

1. Authorize the private repository and branch to connect to Render.
2. Approve the Blueprint's estimated **$37.30 per month** before tax, SMTP, workspace fees, and usage extras.
3. Supply the SMTP credentials and verified sender through Render secret fields, then complete the [deployment checks](docs/deployment.md#provision-and-verify).
4. Update the production Postman environment and submission details once a live URL is verified.

The production API keeps signup provenance as an extra proof alongside the PDF's email and OTP fields. Clients can reuse a cookie or send the signed receipt explicitly. SMTP can deliver a duplicate if the worker stops after SMTP acceptance and before recording delivery. GitHub Actions passed static validation, and a hosted CI run remains pending. Repository upload and assignment submission remain pending.
