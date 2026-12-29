# Interview preparation

1. **Why retain Django User?** It is an assignment requirement and keeps Django's password hashing and authentication behavior.
2. **Why generate usernames?** The User schema requires a unique username. UUIDs meet the requirement while email is the public identity.
3. **How does the database enforce email uniqueness?** The profile has a unique expression constraint on the lowercase canonical email. Concurrent requests that both pass the precheck still serialize at the unique constraint.
4. **What happens when concurrent signup loses the race?** The failed User and profile transaction rolls back, and signup translates the duplicate into a 409.
5. **How is an OTP protected?** It uses a secure six-digit random draw and Django's salted password hashing. Verification compares hashes and limits attempts under a lock.
6. **Why deliver OTP only after commit?** A transaction that rolls back should not send a verification code for a nonexistent account.
7. **How do failed OTP attempts persist?** The increment commits before the API raises the invalid-code error.
8. **How does resend prevent reuse?** It locks the profile, consumes the current challenge, and inserts one replacement. The latest challenge alone is eligible.
9. **How does JWT rotation work?** SimpleJWT blacklists the submitted refresh token and issues a replacement. Rotation serializes on the user row and revalidates after acquiring it.
10. **What does logout revoke?** Logout verifies ownership and blacklists the submitted refresh token. Existing access tokens expire independently.
11. **Why avoid role claims for authorization?** The database profile keeps role and verified state current even for previously issued access tokens.
12. **How are resources protected by ownership?** Event mutations check an object-level permission. Enrollment queries scope to the requesting seeker, and cancel also checks ownership.
13. **What is the critical seat invariant?** The count of active enrollments never exceeds a finite event capacity through the API.
14. **Why lock the Event row before counting?** All writers for that event wait on the same row and see committed counts after earlier writers finish.
15. **Why is a unique constraint still useful?** It enforces no duplicate active booking even if another code path skips the API's duplicate check.
16. **Why use conditional uniqueness?** It allows historical canceled rows for the same event and seeker while restricting active rows to one.
17. **What lock order do related mutations follow?** Enrollment and event changes acquire the Event lock before changing enrollments or notifications.
18. **Why use PostgreSQL for integration tests?** SQLite cannot faithfully exercise PostgreSQL's row-level lock semantics or `SKIP LOCKED`.
19. **What prevents N+1 queries?** The facilitator list uses a filtered count annotation and the enrollment list uses a joined event fetch.
20. **Which indexes matter for notification scans?** A status/retry/ID index orders eligible jobs, and a status/claim-timestamp index supports lease recovery.
21. **Why Celery, Redis and Beat?** Beat enqueues periodic scans, Redis brokers those tasks, and workers process them separately from HTTP requests.
22. **Why persist jobs in PostgreSQL?** Enrollment and job creation commit together, and pending schedules survive worker or broker restarts.
23. **Can SMTP delivery be exactly once?** A crash after SMTP acceptance and before updating the database can cause a retry to send again.
24. **How do workers scale?** Multiple workers use skip-locked claiming across distinct jobs. A single Beat instance is sufficient, and database constraints and locks remain the source of truth.
25. **How would you deploy it?** Build the non-root container, apply migrations through the deployment hook, serve Gunicorn behind the HTTPS ingress, run independently managed worker and Beat processes, and verify readiness and SMTP before sharing a URL.
