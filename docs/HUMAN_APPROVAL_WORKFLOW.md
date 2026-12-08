# Human approval

```mermaid
sequenceDiagram
 participant C as Customer
 participant S as Shopora
 participant A as Administrator
 C->>S: Permit proposal submission
 S-->>C: Pending approval
 A->>S: Decision, reason and exact proposal hash
 S->>S: Lock order and recheck quantities, balance and policy
 S-->>A: Recorded transaction or rejection
 S->>S: Queue demo notification
```

Approval expires after seven days. A repeated identical decision returns the existing result. The API rejects changed versions, conflicting decisions and non-administrator approvals.
