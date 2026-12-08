# Shopora V2 architecture

The public Render Free service runs the storefront, FastAPI, authenticated commerce and agent orchestration. Neon stores checkout events, refund proposals and approvals, customer session history, evaluation jobs and reports. SQLite remains supported for local commerce and tests.

```mermaid
flowchart LR
  Browser --> Render
  Render --> Neon
  Render --> Groq
  Render --> Brevo
  Host[GitHub Actions quality runner] --> Neon
  Host --> Groq
  Host --> Embedding[FastEmbed CPU]
```

The stable pre-upgrade revision is tagged `shopora-core-stable`. Render can redeploy that Git revision if an upgrade fails. The upgrade creates tables and adds nullable or defaulted queue columns. Rollback retains those tables and their data. The legacy revision lacks V2 controls for orders backed by a payment ledger, so pause V2 operations during an application rollback.

## V2.1 returns architecture

```mermaid
flowchart LR
    Customer --> Storefront
    Storefront --> API[FastAPI]
    API --> Pricing[Minor-unit accounting]
    API --> Evidence[Image validation and normalization]
    API --> Agent[Groq or Gemini tool loop]
    Agent --> Policy[Keyword and policy semantic retrieval]
    Admin --> API
    Evidence --> Neon[(Neon PostgreSQL)]
    Pricing --> Neon
    API --> Neon
    Neon --> Outbox[Branded notification outbox]
    Outbox --> Brevo
    Neon --> Runner[Independent GitHub Actions runner]
    Runner --> Neon
```

The purchase snapshot stores discounts, tax and shipping for priced checkout. Transactions serialize on the order record. Evidence updates revise the exact approval digest. Replacement approval reserves stock and a separate quantity ledger prevents those units from being refunded. Raw evidence stays in private database storage.
