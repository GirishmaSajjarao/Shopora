# Agent security

Authentication determines ownership in every lookup. Cross-customer IDs return an order-not-found response. Model tool names are allowlisted and inputs validated before SQL execution. User chat and tool output cannot grant access. The model cannot approve or execute a refund. A version mismatch, excessive quantity or amount, duplicate request, or stale proposal triggers a checked outcome. The API and database both enforce refund authority.

The assistant strips configured secrets and obvious email or card-like values from stored text. It does not request payment credentials or upload evidence. Worker and application credentials stay outside frontend assets and Git.

## Evidence and fulfillment controls

Evidence requires customer ownership and an open, supported fault claim. Each upload streams with a 1 MiB limit, decodes only approved image formats, rejects oversized pixel counts and animated images, and is re-encoded as a single JPEG. The server discards original file names, EXIF and embedded metadata. Files are served only after authenticated ownership or administrator checks as private, non-cacheable attachments. The order lock and global storage reservation enforce concurrency limits. No external object store or public media route is used.

The customer agent has no evidence download tool, email dispatch tool, admin decision tool, or unrestricted SQL capability. Every approved replacement reserves stock in the same transaction as the audit event. Refund approval covers the evidence digest as well as the financial quote. Outbox retries carry a stable provider idempotency key and do not repeat payments or refunds.

The public synthetic acceptance confirmed actual Brevo delivery of the workflow emails. The HTML completion message included request and transaction IDs, the exact approved amount, product data and the simulation notice. PostgreSQL fingerprints verified that evidence, approval and replacement records remained identical after a Render redeploy. [Final validation](FINAL_VALIDATION_REPORT.md)
