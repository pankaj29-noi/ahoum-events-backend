# API examples

Use the [Postman collection](postman/Ahoum-Events.postman_collection.json) for role setup, event creation, booking and cancellation. To follow the flow manually:

1. `POST /auth/signup` with email, password and either `Seeker` or `Facilitator`.
2. Read the email in Mailpit. Preserve the signup cookie or send the signup response value as `X-Signup-Receipt`. See [OTP details](otp-contract.md). `POST /auth/verify-email` with the email and an OTP string like `"000042"`.
3. `POST /auth/login`, then pass the returned access JWT in the Authorization header.
4. With a facilitator token, `POST /events` with a title, description, language, location, future `starts_at`, later `ends_at`, and optional positive `capacity`.
5. With a seeker token, `GET /events?location=Delhi&language=English&q=meditation`, then `POST /events/1/enroll` using the selected event ID.
6. Use `GET /enrollments` to see active and canceled items. `POST /enrollments/1/cancel` uses the returned enrollment ID.
7. To refresh, send the last refresh token in `POST /auth/refresh` and replace both stored tokens. Logout takes that refresh token and an access token for the same account.

Capacity conflicts return HTTP 409:

```json
{"detail":"Event capacity has been reached.","code":"event_full"}
```

The [exported OpenAPI schema](openapi.yaml) documents the request bodies and response structures.
