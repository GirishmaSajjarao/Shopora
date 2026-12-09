# Shopora V2.1 completion matrix

The application uses the existing free Render service, Neon PostgreSQL, Groq, Brevo, and standard GitHub-hosted public runners. Existing V2 releases remain traceable through the baseline and V2 stable tags.

| Original brief section | Implementation and verification |
| --- | --- |
| 1–5 Project, stable baseline and delivery | Existing catalogue, database, providers and UI retained. V2.1 is developed on its own branch from main. The verified V2 tag remains available. |
| 6 Agent architecture | Native Groq and Gemini adapters, bounded state machine, typed input, deadlines, provider quotas and persistent sessions. Hosted Groq policy-tool selection, citations, and persistent multi-turn context verified after the V2.1 deployment. |
| 7 End-to-end agent workflow | Owner-scoped verification, cited policy, deterministic eligibility, risk, exact proposal, authenticated review and simulated ledger. Customer can withdraw pending refund requests. Unshipped cancellation uses the same administrator approval and restores inventory on settlement. |
| 8 Agent tools | Six customer tools. Business-rule functions combine ownership, eligibility, balance, risk and quote validation. Approval and execution remain privileged. No direct SQL interface. |
| 9 Policy retrieval | Keyword ranking, policy-domain semantic vectors, metadata filtering, versioned citations, conditions, validation and category windows. Corpus and rules are maintained in the repo. No vector database or remote embedding credential is required for policy retrieval. |
| 10 Payments | Six demo methods, recorded lifecycle events, checkout price preview, owned receipts, idempotency and deterministic failure modes. COD remains a simulated immediate capture. |
| 11 Accounting | Stored item prices, largest-remainder order discounts, exact integer tax and quantity allocation, conditional express fees, stock and balance locks and reconciliation. |
| 12 Approval | Digest binds proposal and evidence. Owner withdrawal and information holds prevent settlement until an authorized administrator reviews the current proposal. Approval records include time, identity and reason. |
| 13 Memory | Recent structured session history and persistent tool and run metadata. Owner-only session access. Bounded history. Long-term free-form profiling is outside this implementation. |
| 14 Risk | Explainable high-value, frequency and prior-refund indicators; ownership, quantity and duplicate checks reject invalid operations. No protected-profile fields or LLM fraud accusations. |
| 15 Database | Additive SQLite/PostgreSQL schema, indexed queues, FK and unique constraints, UTC timestamps and financial transactions. Tests exercise prior rows and restart persistence. |
| 16 Customer center | Direct form and assistant, quantity and reason, previews, calculation breakdowns, evidence, status dates, email status, receipts and replacement tracking. |
| 17 Admin dashboard | Refund approval, rejection, evidence requests, exact proposal review, replacement transitions, approval rate, financial volumes, mean processing time, department and reasons charts. |
| 18 Operations | Persistent execution ID, state, tool outcomes, citations, recorded provider/model, tokens, latency and redacted errors. No model chain-of-thought. Raw prompts and full tool outputs are intentionally excluded from the operations view. |
| 19 Transactional email | Persistent outbox, bounded retry and branded text/HTML for payment, refund stages and replacement stages. Brevo acceptance and end-delivery are distinct states. |
| 20 Cloud evaluation | GitHub-hosted jobs run against an isolated database role with fenced claims and schedule-based reconciliation. Authenticated dispatch was used for acceptance. An event-driven GitHub dispatch credential is optional. |
| 21–22 Quality Lab scenarios | Existing framework integrations retained. 80 curated evaluation cases and 81 deterministic financial cases. Reports distinguish scored fixtures from live application runs. |
| 23 Reports | Four export formats, recorded framework/model/runtime details, history, scores and links to independent workflow runs. |
| 24–25 Security and API | Role and ownership tests, audit and validation, normalized private evidence, capacity guards, idempotent financial operations, and FastAPI schema. |
| 26 Free-tier constraints | No paid add-ons or merchant account. Evidence size is limited to 1 MiB per upload, three files per refund and 24 MiB of persisted evidence for this demo. |
| 27–31 Tests, deployment and performance | Feature CI gates promotion. Regression, fixture scores, workflow recovery, deployment and production verification are recorded in the final validation report. |
| 32–35 Documentation, release and data protection | README, architecture, schema, API, security and framework results accompany the release. Hosted acceptance uses synthetic data and simulated funds. Actual deployment IDs and release claims are added only after verification. |

## V2.1 scope checkpoints

| Requested item | Evidence |
| --- | --- |
| 1 Evidence | SQLite regression exercises invalid content, overflow, unauthorized access, deduplication, stale approvals and private downloads. PostgreSQL test additionally restarts with the binary evidence saved. |
| 2 Replacement | Valid forward transitions with stock reservation, unique requests, audit log and simulated tracking. Existing quantities cannot also be refunded. |
| 3 Financial correctness | Snapshot and allocation tests cover discounts, tax, express shipping, partial quantities and past refunds. |
| 4 Hybrid policy | Tests include semantic-only paraphrases with zero lexical score and department-based exclusion. |
| 5 Analytics | Admin-only counts, approval rates, timing, total amounts, categories, reasons and time series. |
| 6 and 13 Notifications | Outbox tests and HTML escaping. Messages identify orders, requests, approved amounts, products and transactions where applicable. |
| 7 Hosted rubrics | Initial hosted reports 23–25 record financial accuracy 1.0, risk explanation 0.2, workflow state 1.0. The risk run used an eligibility/tool fixture with no supporting risk facts. Fresh hosted controls in report 27 scored 1.00 for the evidence-grounded explanation and 0.00 for the unsupported allegation at the unchanged 0.70 threshold. |
| 8 Worker recovery | The first hosted attempt was intentionally cancelled after its lease was recorded. The unchanged lease expired naturally, a second runner completed the original job, and duplicate enqueue returned HTTP 409. See the final validation report for run links. |
| 9 Agent security | Owner, strict tool allowlist, real approval role, evidence-version binding and provider-state regression coverage. |
| 10 Brief review | This matrix tracks each original section. |
| 11 Regression | CI and targeted production acceptance are tracked separately. |
| 12 Independent service | Public Render service and GitHub Actions execution are independent of a local Python worker. |
| 14 Data preservation | Additive tables; original data and V2 release remain available. |
| 15 Documentation | Architecture, security, API, reports and README are updated with this matrix. |

Production checks confirmed the feature and main workflows, public storefront and admin paths, independent framework scoring, natural first-lease expiry, and the hosted retry ceiling. Same-commit restart `dep-dccf1ptbedkc73dvqjog` matched all 19 PostgreSQL table fingerprints and preserved the session and reports. The deployment continued to use scheduled evaluation pickup and authenticated dispatch for the acceptance jobs. [Verified test report](FINAL_VALIDATION_REPORT.md)
