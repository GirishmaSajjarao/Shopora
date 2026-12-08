# Security

Protected routes require a bearer JWT with an expiration and a verified account. Administrator routes check the current database role. Framework QA uses dedicated synthetic identities. Promptfoo receives an allowlisted environment, a temporary working directory, and captured output after configured secrets are checked.

The sample environment previously contained credential-shaped values. The sample now contains blank fields. Review any prior copies or Git history and treat values that were ever valid as exposed. The active environment was preserved.

This remains a local demonstration. The login endpoint limits failed attempts in a process-local window keyed by client and email. OTP verification consumes an attempt atomically. The API and storefront send framing and content-type headers. Shared login limits, deployment secret validation, session revocation, and dependency auditing need further work before internet exposure.

## Cloud controls

The cloud service validates its SQLite path, credentials, explicit cross-origin settings, and Gemini budget at startup. Cloud startup requires OTP, rejects the published demo credentials, and caps email delivery attempts at 100 per UTC day per process. Live assistant traffic is capped at six requests per account per minute and two concurrent requests per application process. Gemini pacing and the daily budget are process-local and reset on restart. Report access and evaluation execution remain protected by backend administrator authorization. Use a single instance with SQLite.
