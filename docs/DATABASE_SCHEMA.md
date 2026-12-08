# V2 database schema

```mermaid
erDiagram
 USERS ||--o{ ORDERS : places
 USERS ||--o{ PAYMENTS : attempts
 ORDERS ||--o| PAYMENTS : captures
 ORDERS ||--o{ PAYMENT_ITEMS : records
 ORDERS ||--o{ REFUND_REQUESTS : has
 REFUND_REQUESTS ||--o| REFUND_TRANSACTIONS : records
 REFUND_REQUESTS ||--o| REFUND_NOTIFICATIONS : queues
 PAYMENTS ||--o{ PAYMENT_EVENTS : appends
 USERS ||--o{ REFUND_AGENT_SESSIONS : owns
 REFUND_AGENT_SESSIONS ||--o{ REFUND_AGENT_TOOLS : audits
```

Delivery timestamps are recorded in `demo_deliveries`. The evaluation job table gains an attempts counter and lease claim ID. Startup applies additive schema changes. Existing SQLite and Neon records remain in their original tables.
