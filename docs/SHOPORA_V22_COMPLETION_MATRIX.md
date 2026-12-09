# Shopora V2.2 completion matrix

| Phase | Implementation and validation |
| --- | --- |
| 1 Stable baseline | Dedicated V2.2 branch from verified V2.1. Original release tag retained. |
| 2–3 Chat privacy | Fresh panel and owner/role/sign-in scoped session. Delayed replies fenced. Automated tests cover legacy history, cross-role and cross-user access, browser close, reopen and reset. |
| 4 Customer account | Profile/avatar, verified email changes, private addresses, orders, PDF receipts, tracking, security, real inbox, browsing consent, support and data controls. |
| 5 Product experience | Same-department comparison, opted-in account history, verified reviews and moderation, on-demand summaries, one-shot alerts, and stored coupon allocation. |
| 6 Interface | Existing storefront design with a responsive account workspace, owned product controls, assistant controls and empty states. |
| 7 Administration | Real-record customer, support, review, coupon, inventory, sales, refund, replacement, notification and agent views. |
| 8–9 Persistence and security | Additive schema on SQLite and PostgreSQL, synthetic migration rehearsal, role-filtered API, expiring recovery challenges and transactional discounts. |
| 10 Regression | Existing tool and browser suites plus V2.2 account, chat, and product cases. |
| 11–13 Release | Production deployment identifiers, hosted tests and tag are recorded after the release gates pass. |

## Deployment limits

The demo uses free-tier infrastructure, clock-limited regular chat sessions, a private account-history preference, manual review of removal requests, and simulated transactions. Historic tracking events and registration dates are displayed only when recorded. Review summaries require three approved reviews. Inventory alerts are one-shot subscriptions and are triggered by the supported product-edit event.
