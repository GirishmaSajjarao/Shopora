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
