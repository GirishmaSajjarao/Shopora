# Changelog

## Render Free startup

- Accept explicit boolean values for the cloud database mode and reject ambiguous values.
- Normalize database paths, create missing parents under the temporary root, and validate both cloud storage modes in regression tests.
- Document the existing Render service settings and HTTPS OTP requirements.

## Local upgrade checkpoint

- Corrected Promptfoo working-directory paths and assertion failure classification.
- Added a quota-free Promptfoo suite and JSON reporting.
- Added bounded catalogue retrieval and clickable product references.
- Tightened bearer authentication and configured-secret response handling.
- Added an optional daily Gemini request budget.


## Storefront redesign

- Replaced category-based product photos with a persistent product-ID image manifest and local WebP photography.
- Added keyboard search, comparison, galleries and a step-based simulated checkout.
- Refreshed OTP, shopping assistant, admin overview and Quality Lab layouts and controls.
- Added browser verification with disposable application data, viewport checks and captured screenshots.

- Added shareable product and filtered catalogue URLs, browser history navigation, and browser-local recently viewed products.

- Added project-relative storefront assets, a GitHub Pages portfolio catalogue, and optional hosted HTTPS API connectivity.

- Added a single-origin Render Blueprint, cloud container stage, deployment guardrails, and network-isolated cloud smoke tests.

## V2

Added tool-calling refund assistance, simulated payment and refund accounting, approval-bound proposals, and an independent GitHub Actions evaluation workflow.

## Shopora V2.1

The release adds private photo evidence, stock-checked simulated replacements, exact discounted and taxed refunds, pre-dispatch cancellation, cited policy retrieval, administrator analytics, and a persistent branded Brevo outbox. These changes add tables without deleting the V2 ledger or Quality Lab history. The prior V2 stable tag remains available for rollback.

## V2.2

Introduces disposable regular assistant sessions and the private customer account center, live catalogue-based comparisons, verified review moderation, subscribed inventory alerts, and checkout coupon reconciliation.

## V2.3 Quality Lab Report Center

- Replaced the stacked history list with searchable, paginated table, card and virtual folder views.
- Added report details, private favorites and archives, compatible comparisons, historical analytics and bulk ZIP downloads.
- Added backward-compatible report indexes for SQLite and PostgreSQL and preserved existing job runners, exports and evidence.

## V2.3 premium management rollout

- Route current My Orders returns through the existing refund quote and proposal workflow, with item selection, notes and approval.
- Add bounded order and customer directories, authorized details, minimized CSV exports, account suspension and audit.
- Organize refund operations into approval, history, cancellations, replacements, ledger, analytics and agent sections.
- Separate evaluation job execution status from evaluation outcome in Quality Lab.
- Keep mobile status messages clear of the assistant and display recorded captured order amounts accurately.
