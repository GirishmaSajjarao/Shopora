# Refund assistant workflow

```mermaid
flowchart TD
  A[Authenticated customer request] --> B[Claim turn lease]
  B --> C[Model selects owner-scoped tool]
  C --> D[Verify order and policy]
  D --> E{Customer permits proposal}
  E -->|Yes| F[Persist amount, lines, risk and version]
  E -->|No| G[Explain or ask for missing information]
  F --> H[Await administrator]
  H -->|Approve| I[Revalidate and commit simulated refund]
  H -->|Reject| J[Persist denial]
  I --> K[Queue email update]
  J --> K
```

The request retains a deterministic proposal hash. A resolved proposal is idempotent for the same decision. An expired or changed proposal requires a fresh review.
