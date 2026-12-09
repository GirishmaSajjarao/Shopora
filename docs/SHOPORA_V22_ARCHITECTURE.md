# Shopora V2.2 architecture

```mermaid
flowchart LR
  Browser --> API[FastAPI]
  API --> Chat[Bounded in-process chat sessions]
  Chat --> Groq
  API --> DB[(PostgreSQL or SQLite)]
  DB --> Outbox[Brevo outbox]
  Outbox --> Brevo
  Runner[Independent GitHub Actions evaluation] --> DB
  API --> Refund[Persistent refund agent]
  Refund --> DB
```

Disposable chat belongs to the authenticated account, sign-in session, and assistant role. Reload or reopen starts a fresh conversation. The persistent refund agent uses its original durable workflow store and keeps its approval boundary. Additive database setup introduces private account data, security events, tracking, inboxes, reviews, stock alerts and coupon accounting.
