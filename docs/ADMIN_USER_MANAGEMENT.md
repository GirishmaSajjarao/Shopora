# Users and Customers

The administrator directory shows bounded results and searchable customer ID, name and email. Filter by verification and suspension status. Email appears in the authorized detail drawer. Orders, refunds, replacements, support and security summaries use explicit field lists. The finance summary uses captured and refunded simulated minor units.

Choose a reasoned action in the drawer to add a note, revoke sessions, suspend or restore a customer. Suspension serializes with login, revokes current sessions and denies new access. Restoration allows a fresh sign-in. It leaves revoked tokens invalid. The audit stores actor, target, action, reason, timestamp and the previous and updated account states.

The CSV includes only customer ID, verification, account state and registration date. Export at most 500 matching records. Analytics use recorded registrations, order frequency, refunds and support totals. The original support and anonymization paths remain available through Customer experience.

Endpoints are under /api/admin/customer-directory. Management access is administrator-only. Passwords, hashes, verification and recovery codes, session secrets, unrelated messages and delivery addresses are excluded from these responses.
