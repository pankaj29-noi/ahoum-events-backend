# Deploy on Render

The Blueprint declares a Docker web service, PostgreSQL 17, Render Key Value, a Celery worker, and one Celery Beat instance. The declared plans incur charges. Review the pricing and obtain permission before creating resources. The Blueprint uses Render's Docker command override, private datastore URLs, and web pre-deploy hook. [Render Blueprint reference](https://render.com/docs/blueprint-spec)

1. Push the source to a private repository you authorize Render to read.
2. In Render, create a Blueprint from that repository and review the five resources and initial costs.
3. Provide a strong random Django secret of at least 50 characters for all three Django processes. Provide your SMTP hostname, username, password, and verified sender for the web and worker services. The Blueprint assumes port 587 with STARTTLS. Set the variables in the dashboard on existing services when adding or rotating values.
4. Deploy the web service and confirm its pre-deploy migrations succeed. The image includes WhiteNoise static files for admin and API documentation.
5. Use the Render-issued hostname for the API and verify `/health`, `/health/ready`, and `/api/docs/` over HTTPS.
6. Sign up using two addresses you control, receive and verify both OTPs, log in, create a future event, and enroll. Confirm the worker reports ready and Beat periodically enqueues the due-job scan. Verify both scheduled messages through your SMTP provider.
7. Add the verified URL to the production Postman environment and submission notes.

Keep Beat at one replica. Web and worker replicas share PostgreSQL and Redis. For a custom domain, include its hostname in `DJANGO_ALLOWED_HOSTS`. Restrict HTTPS proxy headers to the trusted reverse proxy when adapting to a different host. The API and admin use same-origin defaults. Configure explicit origins if you add a browser client on a separate origin.

No cloud resources were created. Public verification needs an approved hosting account, a repository connection, paid-plan approval, and SMTP credentials.
