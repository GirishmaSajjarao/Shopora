# Shopora V2.3 management architecture

~~~mermaid
flowchart LR
    C[Customer browser] --> A[Owner-scoped order and returns APIs]
    S[Administrator browser] --> B[Role-protected management APIs]
    A --> D[(SQLite or PostgreSQL)]
    B --> D
    B --> E[Versioned refund review]
    E --> D
    E --> N[Brevo outbox]
    Q[GitHub Actions evaluation worker] --> D
    D --> R[Report summaries and immutable QA evidence]
~~~

FastAPI enforces ownership before opening order details and administrator role before customer management, exports and report operations. Bounded list queries use separate summary and detail projections. SQLite and Neon PostgreSQL use additive account state and audit tables. The same owner, financial and version checks serve return requests from My Orders and the customer assistant.

Page-specific workspaces reuse the storefront theme, sticky navigation and responsive controls. The static GitHub Pages preview ships catalogue and storefront assets. Hosted accounts and management use the existing Render service and Neon.

The stable deployment and test evidence are listed in the [validation report](PREMIUM_MANAGEMENT_VALIDATION.md). Use the [completion matrix](PREMIUM_MANAGEMENT_MATRIX.md) for outstanding scope.
