# V2 API

| Method and route | Access | Purpose |
| --- | --- | --- |
| POST `/api/checkout` | Signed-in user | Demo method, outcome and idempotency key |
| GET `/api/payments/{payment_id}` | Owner | Payment receipt and balances |
| GET and POST `/api/refunds` | Owner | List and propose simulated refunds |
| GET `/api/refunds/policy` | Signed-in user | Authoritative versioned policy |
| GET `/api/refund-agent/sessions` | Owner | Persisted conversations |
| POST `/api/refund-agent/turn` | Customer | Authenticated tool-using conversation |
| GET `/api/admin/refunds` | Administrator | Proposal review and decision audit |
| POST `/api/admin/refunds/{rid}` | Administrator | Hash-bound decision |
| POST `/api/admin/refunds/{rid}/notify` | Administrator | Retry persisted demo notification |
| GET `/api/admin/refund-agent/tools` | Administrator | Redacted tool telemetry |
| GET and POST `/api/admin/qa/evaluations` | Administrator | Worker queue and configuration |
