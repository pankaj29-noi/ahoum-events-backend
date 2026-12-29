# Database decisions

Django uses its built-in User model. UserProfile holds a OneToOneField and a functional unique index on the lowercase normalized email. The same canonical address is populated in User.email when the two records are created.

Event date consistency and positive optional capacity are protected with check constraints. Foreign keys enforce referential integrity. Enrollment uses a partial unique constraint on event and seeker for enrolled rows. Canceled rows retain their enrolled and canceled times, which makes re-enrollment independent. A separate check enforces status and cancellation timestamp consistency.

Enrollment, cancellation, capacity changes and deletion serialize their writes through an Event row lock. The transaction checks event time, duplicate active booking, and occupancy after acquiring the lock. Different events can accept bookings in parallel. The event lock deliberately serializes a popular event's inventory. A maintained seat counter would avoid count scans but would require reconciliation and stricter mutation controls. Current active counts use an event/status index, and the facilitator list uses one filtered aggregate.

The database indexes event start, end, creator, normalized location and language. Enrollment has composite event/status and seeker/status indexes. Notification scans have separate due and stale-processing indexes. Keyword search uses case-insensitive substring matching. Add a trigram index only after execution plans and representative data justify it.

The migration sequence preserves the first local project's profiles, role assignments and enrollment history. Previously active users are backfilled as verified. Pending signups from before the signed-cookie change need to restart signup after their code expires. The earlier SQLite project was a local prototype. This version runs on PostgreSQL. Legacy zero-capacity rows are migrated to capacity one because the final specification requires positive capacity.
