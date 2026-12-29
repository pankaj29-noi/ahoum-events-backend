# Ahoum Events Platform — submission notes

Django and PostgreSQL backend for event search and booking. Includes default-User authentication, verified role authorization, transactional cancellation and booking, and durable scheduled notifications.

| Submission item | Location or status |
| --- | --- |
| Repository URL | Pending an authorized GitHub upload |
| Live API URL | Pending Render deployment |
| Local Swagger | [Swagger UI](http://127.0.0.1:8000/api/docs/) |
| Postman | [Ahoum collection](docs/postman/Ahoum-Events.postman_collection.json) |
| OpenAPI export | [OpenAPI YAML](docs/openapi.yaml) |
| Requirements | [Traceability matrix](REQUIREMENTS.md) |
| Verification | [Test and runtime results](docs/verification.md) |

```bash
cp .env.example .env
docker compose up -d --build --wait
docker compose exec web pytest -q
```

Docker and both scheduled email workflows were verified locally. The PostgreSQL suite passed 44 tests with 95% line coverage. The Mailpit-linked Newman run passed all 56 assertions. SMTP can issue a duplicate in the send/commit crash window. The Render Blueprint is ready for the authorized repository connection, platform resources and SMTP credentials, followed by live smoke tests. See [deployment](docs/deployment.md) and the [independent audit](docs/audit.md).
