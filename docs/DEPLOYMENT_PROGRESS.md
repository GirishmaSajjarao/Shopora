# Full-stack deployment progress

- Existing Render service is **Shopora**, ID `srv-dcbt7b6q1p3s73bq3d1g`, in Singapore on the Free Docker plan. It tracks GitHub `main` with auto-deploy enabled. The Dockerfile is `backend/Dockerfile`, build context is `.`, and the image supplies the startup command.
- Render deployment `dep-dcbtj3kipgvc7388nu3g` attempted commit `b9d4341` and failed at database validation before Uvicorn listened. The Render API confirmed the service lacked both `ALLOW_EPHEMERAL_DB` and `DATABASE_URL`. The old guard defaulted to persistent storage at `/data`, and the Free instance has no disk.
- Updated and read back `ALLOW_EPHEMERAL_DB`, `DATABASE_URL`, `SHOPORA_IMAGE_PROFILE`, `EMAIL_PROVIDER`, `GEMINI_DAILY_REQUEST_BUDGET`, `WEB_CONCURRENCY`, and the `/api/ready` health path. Existing administrator, JWT, SMTP, and Gemini secrets were preserved.
- The previous verified main revision, `b9d4341`, passed both [Offline tests](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48036748967) and [Pages deployment](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48036749082). The constrained Free image peaked at 71 MiB. The storage revision adds coverage for boolean parsing, persistent and ephemeral roots, directory creation, and invalid URLs. Local Windows Pytest passed all 15 tests, and a Python 3.13 Uvicorn smoke with synthetic credentials verified temporary SQLite startup, health, readiness, storefront assets, catalogue, and the admin boundary. The Linux Docker engine was unavailable on the workstation, so Docker smoke validation ran through the verification branch.
- Render deployment `dep-dcbubo68bjmc73acu4c0` successfully launched `13961aa` after the owner supplied the administrative password and Resend settings. The [live storefront](https://shopora-0xlw.onrender.com/) passed health, readiness, catalogue and admin checks. Quality Lab passed 25 API assertions and served all four report formats.
- Resend accepted an OTP request to its simulated recipient, and the app blocked login before verification. The configured key could send mail but could not read the simulated message to complete the OTP exchange. Gemini generation worked from the workstation but failed from Render with Google HTTP 400 FAILED_PRECONDITION. [GitHub Pages preview](https://girishmasajjarao.github.io/Shopora/) remains available.

- Linux GitHub Actions passed the full and Render Free image smoke tests for verified source `7bcfc40` and the offline storefront and Promptfoo regressions. [Verification run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48041661540)

## Hosted provider and database checkpoint

- The public service remains on [Render Free](https://shopora-0xlw.onrender.com/), deployment `dep-dcbue68ae00c73be6kvg` at `b577e4f`. Render compute is $0 per month. This revision uses ephemeral SQLite and the existing Resend test sender.
- Google returned HTTP 400 FAILED_PRECONDITION with a location rejection from the Singapore Render instance. The same model and key succeeded from the workstation. Render documents shared regional egress, and a matching Google developer forum report describes the same Singapore symptom. Google has not confirmed the cause of its network classification. [Render egress](https://render.com/docs/outbound-ip-addresses) ? [Google developer forum report](https://discuss.ai.google.dev/t/gemini-api-returns-location-unsupported-from-render-singapore-despite-successful-local-requests/210058)
- The application supports opt-in Groq using `openai/gpt-oss-20b` with the same pacing, request budget, retrieval and evaluator path. A new account or key is needed before a hosted model request. [Groq free rate limits](https://console.groq.com/docs/rate-limits)
- Neon was selected for the database. Its Free plan lists 1 GB per project and 100 compute-unit hours per project per month. Supabase Free lists 500 MB and may pause after inactivity. A dedicated empty Neon database can be initialized from Shopora's public catalogue. [Neon pricing](https://neon.com/pricing) ? [Supabase billing](https://supabase.com/docs/guides/platform/billing-on-supabase) ? [Supabase pausing](https://supabase.com/kb/faqs/platform/free-project-pausing)
- The PostgreSQL 17 CI job passed registration, invalid and expired OTP rejection, resend throttling, login, catalogue IDs, cart, wishlist, checkout, administrator authorization, and 25 genuine API regressions. A second application process verified the customer account, order, wishlist, QA report and QA job remained available. OTP delivery was stubbed in this test. [PostgreSQL verification run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48132875908)
- Brevo Free lists 300 daily sends. Brevo may temporarily rewrite a verified free-mail sender address for transactional email. Sender verification and a real inbox test are still required. Gmail SMTP and Resend remain selectable. [Brevo Free limits](https://help.brevo.com/hc/en-us/articles/208580669-FAQs-What-are-the-limits-of-the-Free-plan) ? [Brevo sender rewriting](https://help.brevo.com/hc/en-us/articles/14925263522578-Comply-with-Gmail-Yahoo-and-Microsoft-s-requirements-for-email-senders)
- Render credential staging uses `GROQ_API_KEY`, `SHOPORA_POSTGRES_URL`, `BREVO_API_KEY`, and `BREVO_EMAIL_FROM`. Once staged, verify the configured free-tier accounts before switching `SHOPORA_AI_PROVIDER`, `GROQ_MODEL`, `DATABASE_URL`, `ALLOW_EPHEMERAL_DB`, `EMAIL_PROVIDER`, and `EMAIL_FROM`. PostgreSQL requires TLS in cloud mode. No SQLite customer, order or report data has been migrated.
- Hosted customer OTP redemption, both hosted AI assistants, and a real hosted PostgreSQL redeploy test remain pending. The full evaluation image retains DeepEval and Ragas through the selected model adapter. Real model-judge scores need working provider credentials and the full evaluation image.
- Live headless Chrome verified the homepage, hero and product images, search, category filtering, and a 390-pixel mobile viewport without browser JavaScript errors. PostgreSQL sessions now require a database-specific audience to prevent tokens from the old SQLite service from being reused during cutover.

## Persistent production and evaluation checkout

The existing Render Free service was switched to Neon PostgreSQL, Groq, and Brevo. Deployment `dep-dcc5k27lk1mc738nuhlg` passed both hosted assistants and real Brevo delivery and redemption. Verification covered invalid and expired codes, the resend limit, customer isolation, catalogue prices, checkout, wishlist, 25 API checks, and all four exports. Redeployment `dep-dcc5m5nf3r2c73bar5dg` preserved the test account, authenticated session, order, wishlist, and report. The 308 live products had matched the original catalogue exactly before cutover. No local SQLite customer data was copied.

The Quality Lab adds a bounded evaluation queue and 54 synthetic cases. The Returns workflow checks delivered-order eligibility, administrator approval and duplicate protection for simulated refunds. [Architecture](AI_EVALUATION_ARCHITECTURE.md) · [DeepEval report](DEEPEVAL_VALIDATION_REPORT.md) · [Ragas report](RAGAS_VALIDATION_REPORT.md)

### Live evaluation and Returns verification

- The public Quality Lab queued and stored 19 genuine framework reports covering all 19 implemented metrics and 28 scored case runs. Unscored cases: 0. See the framework reports for exact scores and failed controls.
- Reports 2 through 7 and the existing administrator session survived safe Render deployment `dep-dcc5u3ff3r2c73bbkhfg`. All four export formats downloaded successfully. The live Returns test verified OTP, eligibility, full simulated refund amount, administrator approval, duplicate prevention, and the customer's order history.
- Peak workstation working set across the separate worker jobs was 391.3 MiB. The resource-capped Render Free Docker smoke reached 71 MiB peak. Render runs the storefront and queue. The full frameworks and optional CPU embedding model execute outside its 512 MB limit.
- The live Playwright smoke verified administrator login, the Returns section and DeepEval/Ragas selectors. Offline CI passed PostgreSQL persistence, 18 workspace Python tests, 22 isolated backend checks, Promptfoo and Playwright. [GitHub Actions](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48145602508)

V2 started from the verified `shopora-core-stable` tag and the `feature/agentic-refunds-cloud-worker` branch.

V2 commit `cf30546` passed main CI and is live on Render Free. Same-commit deploy `dep-dcc6roafngtc73dmtaa0` preserved production records, an existing authenticated session, and both GitHub-hosted evaluation reports. See the final validation report for release limits and verified test results. [Final validation](FINAL_VALIDATION_REPORT.md)

## V2.1 deployment

The feature branch passed Linux CI before main was fast-forwarded to `abcbb42`. Existing Render auto-deployment brought `dep-dccese942hec73eed12g` live. The service continued using Neon PostgreSQL, Groq and Brevo. Main Offline tests and GitHub Pages both completed successfully. [Main CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48240178073) · [Pages](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48240178140)

Same-commit restart `dep-dccf1ptbedkc73dvqjog` preserved 19 PostgreSQL tables, the existing administrator session and verified independent reports 26–28. The release tag points to the previously tested runtime commit. [Final validation](FINAL_VALIDATION_REPORT.md)

## V2.2 deployment

Runtime commit `471ee7d` reached production as `dep-dccg0pk9v7es73alo6a0` and passed a same-commit persistence redeploy as `dep-dccg44s0916s73flrgug`. Main CI and Pages passed. Render stayed on the Free plan. Live email delivery was pending at this checkpoint and later passed. [Main CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48250669496) · [Pages](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48250669628) · [Validation](FINAL_VALIDATION_REPORT.md)

The Quality Lab correction reached production as app commit `380284e`, with worker image pin `ca853af`. Render deployment `dep-dcchqguc6qcc73dq0cgg` preserved existing records and evaluation history. Brevo OTP delivery and password recovery completed the V2.2 release gate. [Production results](FINAL_VALIDATION_REPORT.md)

## V2.3 Report Center rollout

The dedicated Report Center branch was published with feature commit 5bbee23. The V2.2 stable tag is retained for rollback. [Feature branch Linux CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48276629755)

- Feature candidate 02b1ac88878a7f40467f877894ed17fa3eb40e18 passed the full branch workflow and reached main via fast-forward. Render accepted rollout dep-dccil2c9v7es73ap8480 using the existing Free service. [Passing branch CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48278492358)

- Render reported live and logged successful application startup. The production audit verified all 40 previous QA records before new acceptance tests ran. The direct smoke and GitHub-hosted checks produced reports 41 and 42.
- A same-commit redeploy completed as dep-dccima5bedkc73ebshm0. Row fingerprints matched for the verified commerce, QA, queue and account tables. The public app and GitHub Pages preview served successfully. [Main offline workflow](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48279458749)

## Premium management rollout

Render initially deployed e655cfd as dep-dcdnq70u01pc73bdjd40. The same-commit redeploy dep-dcdnsddbedkc739rsn7g preserved audited API responses and the authenticated administrator session. The [premium management validation](PREMIUM_MANAGEMENT_VALIDATION.md) records the verified follow-up and outstanding release scope.
