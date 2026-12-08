# Cloud worker security

The `shopora-evaluations` GitHub environment allows only the main branch. Its encrypted secrets store a worker database URL and Groq key. The PostgreSQL worker role can check and update evaluation jobs and budgets, insert QA reports and use the QA ID sequence. It cannot select the orders or users tables. Pull requests do not run the privileged workflow.

Each job uses a fixed checkout, a validated ID, a single batch, a hard timeout and a shared persistent request budget. Claim tokens prevent a stalled runner from completing a job after a retry has claimed it. Scheduled recovery handles expired leases.
