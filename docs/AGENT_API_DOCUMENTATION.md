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

## V2.1 API

| Endpoint | Access and response |
| --- | --- |
| GET /api/checkout/quote | Customer cart breakdown with compatible pricing and shipping options. |
| POST /api/refunds/quote | Owner-scoped eligibility and simulation amount. |
| POST /api/refunds/{id}/evidence | Owner-only binary JPEG, PNG or WebP upload. |
| GET /api/refunds/{id}/evidence and /{evidence_id} | Owner or administrator. Returns safe metadata or attachment bytes. |
| POST /api/refunds/{id}/cancel | Owner withdraws a pending refund or information hold. |
| GET /api/refunds/{id}/notifications | Owner reads Brevo outbox status without recipient information. |
| POST /api/admin/refunds/{id}/information | Administrator requests evidence against the current proposal version. |
| GET and POST /api/replacements | Customer replacement list and idempotent request. |
| GET /api/admin/replacements | Administrator replacement queue. |
| POST /api/admin/replacements/{id} | Administrator approval, rejection, simulated shipment or delivery. |
| GET /api/admin/refund-analytics | Administrator reporting for 30, 90 or 365 days. |
| GET /api/admin/refund-agent/runs | Administrator-only redacted run details. |
| GET /api/admin/commerce/notifications | Administrator outbox counts. |
| POST /api/admin/commerce/notifications/retry | Administrator starts bounded outbox drain. |
