# Premium management validation

## Verified initial production rollout

- Runtime e655cfd170eb56acb4809988a7380912db9220b8 passed feature CI and main CI. Render deployed it as dep-dcdnq70u01pc73bdjd40, and the application logged successful startup. The existing Render Free plan was retained. [Feature CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48713405049) [Main CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48714137898)
- The PostgreSQL job seeded V2.3 stable in a disposable service and verified the upgraded process and new account-security tables. The local Python suite passed 112 checks and Chromium exercised the storefront, customer management and eight viewport widths.
- The mobile acceptance used a new synthetic Brevo-verified account. The wrong-item wizard created a real pending request for synthetic order 12 with its note and one validated private evidence image. The administrator downloaded the evidence and approved one INR 399 simulated refund. Repeating the approval returned the existing transaction. Brevo notification state was sent for the requested, approved and completed stages. Brevo event history separately confirmed delivery of the three notifications to the synthetic mailbox.
- The live administrator browser searched for the synthetic customer, suspended it, observed rejection of the old session, restored the account and verified the old session remained revoked. A new sign-in succeeded.
- The independent GitHub-hosted DeepEval worker created report 43. Tool Correctness case EV-52 scored 1.0 with zero model quota. [Hosted run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48714243809)
- Original API-visible identifiers were retained for 308 products, 22 customer records, 11 orders, 9 refund requests and 42 QA reports. Existing customer, order, refund and QA responses matched their captured content hashes. Product inventory changed through the synthetic purchase, so product preservation was verified by ID. Direct Neon DNS was unavailable from the workstation.
- The same-commit redeploy dep-dcdnsddbedkc739rsn7g preserved all audited API-visible fingerprints and the administrator session. [Production](https://shopora-0xlw.onrender.com/)
- GitHub Pages passed deployment and returned HTTP 200. Its public scope remains the portfolio preview. [Pages workflow](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48714137869) [Pages preview](https://girishmasajjarao.github.io/Shopora/)

## Scope still open

The 81-item matrix records partially implemented areas. These include historical report drill-down refinements, full server refund pagination and lifetime summaries, a richer structured assistant panel, expanded order and customer analytics, and complete workspace navigation and acceptance. The premium stable tag is gated on that scope. Previous verified rollback tags remain available.

## Verified follow-up deployment

The live Render commit is b88c884aab004c9ada687afdb4f8ef1633851a33 at dep-dcdo5q6q1p3s738geqc0. The public browser verified exact order ID search, captured-amount ordering, the mobile order drawer and toast separation from the assistant. Readiness passed and the audited baseline records remained available. [Feature workflow](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48716452996) [Main workflow](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48717168832) [Pages workflow](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48717168729)
