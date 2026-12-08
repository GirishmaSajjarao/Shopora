# Agent security

Authentication determines ownership in every lookup. Cross-customer IDs return an order-not-found response. Model tool names are allowlisted and inputs validated before SQL execution. User chat and tool output cannot grant access. The model cannot approve or execute a refund. A version mismatch, excessive quantity or amount, duplicate request, or stale proposal triggers a checked outcome. The API and database both enforce refund authority.

The assistant strips configured secrets and obvious email or card-like values from stored text. It does not request payment credentials or upload evidence. Worker and application credentials stay outside frontend assets and Git.
