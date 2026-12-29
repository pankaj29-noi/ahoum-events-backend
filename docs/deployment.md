# Deploy on Render

The [Blueprint](../render.yaml) defines a Docker Django web service, PostgreSQL 17, a private Redis-compatible Key Value instance, a Celery worker, and one Celery Beat worker. Render runs migrations from the web service's pre-deploy command. The production image serves collected static assets through WhiteNoise. The platform provides HTTPS at the assigned hostname and checks `/health/ready`. The application allows that single readiness path to answer the internal HTTP probe directly. Other application routes redirect to HTTPS if the trusted proxy does not indicate HTTPS. [Blueprint reference](https://render.com/docs/blueprint-spec) · [Render deployment hooks](https://render.com/docs/deploys) · [Render HTTPS](https://render.com/docs/tls)

## Cost and approval

| Blueprint resource | Listed price per month |
| --- | ---: |
| Web, worker, and Beat, each `0.5c-512mb` | $21 total |
| PostgreSQL `0.1c-256mb` | $6 |
| Key Value `256mb` | $10 |
| PostgreSQL storage, 1 GB | $0.30 |
| **Estimated total** | **$37.30** |

Prices are USD before tax, workspace fees, external SMTP, and any usage overages. Confirm the total shown by Render before approving. The Blueprint uses paid compute because it needs background workers, a web pre-deploy hook, and outbound SMTP over port 587. [Render pricing](https://render.com/pricing) · [Render SMTP policy](https://render.com/articles/can-i-send-email-over-smtp-from-render)

## Access and credentials

- Authorize a private repository URL and grant a Render workspace access to the selected branch. A scoped Render session is needed for assisted provisioning.
- Approve the displayed recurring charges.
- Enter SMTP hostname, username, credential and verified sender in Render's secret fields for both web and worker. Port 587 and STARTTLS are configured. Keep SMTP credentials in the provider dashboard.
- Generate a private Django secret of at least 50 characters and enter the same value in the web, worker and Beat settings. Render supplies `DATABASE_URL` and `REDIS_URL` from the declared datastores. A custom domain also needs its hostname in `DJANGO_ALLOWED_HOSTS`.

## Provision and verify

1. Create a Blueprint from the authorized repository and inspect the five resources, region, prices and secret fields before applying it.
2. Confirm the web pre-deploy migration completes and the web service passes `/health/ready`. Check `/health`, `/api/docs/` and that the Swagger assets load over HTTPS.
3. Sign up with two controlled addresses. Confirm external delivery of both OTPs, verify them, and use the resulting facilitator and seeker tokens to create an event and enroll.
4. Confirm the worker is ready and Beat is dispatching jobs. Check that the verified seeker address receives both scheduled messages.
5. Put the observed base URL and Swagger URL in the production Postman environment and submission notes.

Keep exactly one Beat instance. The web service and worker share PostgreSQL and Redis. Treat the reverse proxy as the trusted TLS boundary. External deployment requires paid-plan approval, repository access and SMTP credentials. Those resources have yet to be provisioned.
