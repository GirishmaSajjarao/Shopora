# Premium management upgrade

This branch builds on the deployed V2.3 Quality Lab baseline and retains both existing stable tags.

## Legacy return correction

My Orders used the V1 whole-order form even when an order already had a modern payment. The V1 endpoint correctly refused the conflicting request, but returned an internal integration message. Orders with recorded payments now open a preselected return form using the existing proposal and quote endpoints. The form requires a preview before submitting and reports success only after a proposal is recorded. The customer note is stored on the proposal and participates in idempotency validation. The V1 path remains available for older orders.

## Management workspaces

- My Orders includes owner-scoped server pagination, order and product search, fulfillment and payment filters, date range, amount sorting, compact records, readable dates, on-demand details and the preselected return entry point.
- Returns has separate sections for starting a return, assistant, pending requests, history, replacements, cancellations and evidence. It preserves the original proposal, evidence, cancellation and agent contracts.
- Administrator Orders uses the same paginated query for a compact table and on-demand detail drawer, with role-protected customer search. Refund Operations separates approval, history, cancellations, replacements, ledger, analytics, agent operations and legacy returns.
- Users & Customers includes server-paginated search, account and verification filters, an explicitly allowlisted profile and recent orders, refunds, support and security activity. Suspension and restoration require an administrator and a reason. Suspension revokes current sessions. Restoration permits a new login. Administrative notes, explicit session revocation and state actions append audit events. Filtered CSV is capped at 500 rows and contains identifiers and account states. Customer analytics uses aggregate registrations, order frequency, support and refund counts.

## Production checkpoints

| Area | Current scope |
| --- | --- |
| Existing Quality Lab | The stable report center remains in place. Job totals and execution state are displayed separately from evaluation outcome. Queued jobs with a previous attempt count as pending retries. Additional grouping and analytics refinements are outstanding. |
| Orders | Server pagination and authorized on-demand details are implemented. Amount and department filters and a bounded administrator CSV export are implemented. Additional view modes and order analytics are outstanding. |
| Returns | The wrong-item route and categorized sections are implemented. The return wizard preserves item selection, reason and note through preview and approval submission. Evidence is attached to a pending proposal using the existing private upload route. Server-side refund pagination and complete details remain outstanding. |
| Customers | The directory, allowlisted detail and account actions are implemented. The aggregate analytics view and minimized CSV are implemented. Additional cohort views and fine-grained filters are outstanding. |
| Release | This feature branch requires Linux regression, staged PostgreSQL migration and authenticated production acceptance before release promotion. |

The premium stable tag is gated on the mandatory acceptance criteria.


## Data flow

~~~mermaid
flowchart LR
    Customer --> OwnedOrders[Owned order queries]
    OwnedOrders --> ReturnWizard
    ReturnWizard --> Quote[Existing refund quote]
    Quote --> Proposal[Versioned proposal]
    Admin --> Directory[Customer directory]
    Directory --> AccountActions[Audited account actions]
    AccountActions --> Revocation[Session revocation]
    Admin --> Approval[Existing approval queue]
    Proposal --> Approval
    Approval --> Ledger[Simulated ledger]
~~~

The directory and order listings return bounded pages. Individual detail requests enforce role or ownership before loading related records. The account migration is additive and leaves existing account history intact. The GitHub PostgreSQL job seeds the verified stable version in an isolated service and starts the current version against those same test records.
