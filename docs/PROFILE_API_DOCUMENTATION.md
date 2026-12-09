# Profile and product API

| Resource | Access |
| --- | --- |
| /api/account and /api/account/avatar | Customer reads or updates their own private profile. |
| /api/account/addresses | Customer manages and chooses their own shipping addresses. |
| /api/account/orders/{id}/tracking and /receipt | Customer receives owned tracking events or a private simulated payment PDF. |
| /api/account/notifications | Customer reads, counts and marks owned notifications. |
| /api/account/viewed, /preferences, /recommendations, /export and /removal | Customer controls history and personal data. |
| /api/account/security | Authenticated session history, current logout, password change and revocation. Recovery uses a generic public response and a one-time code. |
| /api/account/tickets and /api/admin/support | Customer owns tickets. Administrators manage replies and status. |
| /api/products/{id}/reviews and /api/account/reviews/{id} | Public approved reviews. A delivered purchaser can manage an owned pending or approved review. |
| /api/account/alerts and /api/admin/coupons | Customer manages product subscriptions. Administrators configure validated simulated coupons. |
