# Shopora final validation

## Premium storefront release

Shopora was deployed at http://localhost:8080. Docker Compose configuration validation passed, the frontend image rebuilt and returned HTTP 200, and the existing backend readiness check returned ready. A SHA-256 comparison of the raw public catalogue matched across the frontend rebuild. Product IDs, prices and stock were preserved. The rollout made no database migration and changed no backend source or active environment configuration.

### Root causes and implementation

The previous image function keyed images by department, with an additional name check that sent laptop products to one laptop photo. The previous stylesheet relied on repeated colors, fixed image heights, and a single set of layout rules across storefront and administration. The replacement uses a product-ID manifest, local original images, designed navigation, a responsive hero, and a tokenized theme. Storefront and QA screens share typography, spacing, focus and feedback patterns.

Changes cover `frontend/index.html`, `frontend/Dockerfile`, `frontend/nginx.conf`, the styles and JavaScript under `frontend/assets/`, the image manifest and local assets, and the build, audit and browser scripts under `scripts/`. The new functionality includes keyboard suggestions and history, filters, comparison, gallery zoom, cart management, staged demo checkout, OTP controls, assistant actions, collapsible admin navigation, and filterable QA reports and framework cards.

### Checks and findings

| Check | Observed result |
| --- | --- |
| Catalogue image audit | 308 products across 15 departments, 308 distinct valid primaries, zero exact duplicates, zero missing or broken images |
| Product galleries | Three products have independently generated extra illustrative views |
| Perceptual image similarity | 65 image pairs met the advisory difference-hash threshold. The source contact sheets were inspected for matching product types. |
| Browser regression | Existing Playwright 12/12, saved as QA run 19 |
| Offline regression | 22 passed, plus 8 existing workspace tests. The offline run executed the actual Promptfoo CLI. |
| New browser checks | Storefront discovery, comparison, INR prices, gallery, OTP, cart, checkout, both assistants, admin controls and Quality Lab passed |
| Responsive verification | All eight requested widths fit without horizontal page overflow. Desktop and mobile screenshots were captured and inspected. |
| Runtime errors | No unexpected console errors, uncaught page errors or failed local assets in the browser checks. The inspected service logs had zero frontend error markers and zero backend exceptions or 5xx markers. |
| Local performance | Final desktop Chromium run measured 520 ms first contentful paint and 467,834 encoded bytes of loaded frontend assets. The full referenced image collection is about 2.21 MB. |
| Accessibility | Verified keyboard search, Escape dismissal, visible focus, labelled forms, theme persistence and scoped page overflow. The primary action color pair is 7.34:1 in light mode and 5.49:1 in dark mode. |

The screenshot review caught the container's fallback font and a missing rupee glyph. Local DM Sans and explicit INR prices resolved those presentation issues. [UI testing report](UI_TESTING_REPORT.md) ? [Image audit](IMAGE_AUDIT_REPORT.md)

### Scope and remaining limits

The product images are generated illustrations. Three products have galleries, and small source crops limit detail in large zoom previews. Brands, reviews, discounts and shipping options depend on backend data. Checkout remains simulated. The browser tests used disposable application data, captured OTP delivery locally, and exercised the existing mock chatbot mode. Fresh live SMTP and Gemini evaluations, Lighthouse scoring, cross-engine testing and a formal accessibility audit were outside this release verification.

### Commands used

```powershell
node --check frontend/assets/shopora.js
python -m compileall -q backend tests scripts
docker compose config --quiet
docker compose build frontend
docker compose up -d --no-deps --wait frontend
docker compose ps
Invoke-RestMethod http://localhost:8000/api/ready
Get-Content -Raw scripts/test_storefront.py | docker compose exec -T backend python -
docker compose cp backend:/tmp/shopora-ui-screenshots/. artifacts/ui
```

## Earlier backend validation

## Local deployment

Both Docker images built and the recreated backend became healthy. The storefront returned HTTP 200 and the frontend proxy served all 308 products. The public catalogue response was identical across the final container recreation. The existing Compose volume and active environment file were preserved. A read-only SQLite quick check returned ok, verified all 308 products, and confirmed both QA reports persisted after the last restart. No schema changes were introduced.

```powershell
docker compose config --quiet
docker compose build backend
docker compose build frontend
docker compose up -d --no-build --wait
docker compose ps
Invoke-RestMethod http://localhost:8000/api/health
```

One combined build attempt failed when Windows could not start Docker's credential helper because of paging-file pressure. Sequential builds completed.

## Changes

- `backend/evaluation_v6.py` now uses relative Promptfoo CLI paths and validates the result schema and exit code. The installed Promptfoo 0.125.1 declarations identify NONE, ASSERT, and ERROR as 0, 1, and 2. Assertion errors with a valid failing grade are recorded as failed assertions.
- `backend/quality_v3.py` adds an offline Promptfoo job, cooperative cancellation, progress estimates, and atomic report snapshots. Startup marks unfinished jobs as interrupted and preserves their results.
- `backend/retrieval.py`, `backend/main.py`, and `backend/Dockerfile` integrate bounded catalogue retrieval, database-backed product references, exact-price and budget filters, bounded chatbot context, bearer validation, sign-in throttling, atomic OTP attempts, a readiness check, and JSON exports.
- `backend/gemini_v5.py` adds a process-local daily request budget and jitter. `frontend/index.html` adds the offline suite, JSON downloads, clickable product references, an administrator overview with recorded sales, an order-status chart and inventory filters, and reduced-motion and focus styles.
- `backend/offline_tests/test_promptfoo.py` and `test_retrieval.py` are new. The bundled regression suite, Pytest runner, and CI were updated. Existing framework dependencies were retained. Compose now checks database readiness and Nginx adds basic security headers.
- The environment sample and README were updated. New architecture, implementation progress, API, testing, security, deployment, troubleshooting, version, and changelog documents are linked from the project documentation.

## Verification

- Python compilation and embedded JavaScript syntax checks passed.
- An isolated container with networking disabled ran 15 Promptfoo tests successfully. Real CLI cases covered correct and incorrect price, unavailable products, fabricated prices, expected refusal, and synthetic disclosure. Parser and process tests covered missing and malformed reports, invalid scores, timeout, invalid configuration, relative paths, and genuine execution failures.
- A live run against synthetic catalogue text produced DeepEval 3.7.8 relevancy and faithfulness scores of 1.0 with reasoning for both. Ragas hit HTTP 429 at the eight-request cap of that combined verification process. On a separate run, Ragas 0.2.15 returned faithfulness 1.0 using two requests. A one-request synthetic Gemini response also passed the real Promptfoo exact-price assertion with score 1.0.
- The first browser verification completed all six offline Promptfoo cases from Quality Lab, downloaded its JSON report, and ran all 12 bundled Playwright checks successfully.
- Warm retrieval averaged 10.54 ms over 100 iterations using 308 synthetic catalogue rows in the Docker backend. HTTP load testing was outside this measurement.
- The final offline container run passed 22 checks across Promptfoo, retrieval, and bundled API and security regression, then passed all 8 existing workspace tests. Pytest emitted an upstream Starlette/AnyIO deprecation warning. The regression suite includes job cancellation and snapshot preservation, scoped order and chat visibility, OTP, sign-in throttling, readiness, and protected report exports. The deployed Quality Lab Pytest runner also reported all six bundled integration tests as passed.
- Final Chromium verification showed the admin order chart, filtered inventory by department, and opened provider usage. Quality Lab run 15 passed 6/6 and its JSON report downloaded from the UI. Run 16 passed 12/12 Playwright checks.
- Customer and administrator chatbot HTTP endpoints each returned 200 in Gemini mode using a disposable SQLite database. The customer answer included the exact fixture price and the expected product reference.
- VS Code displayed ten Pylance warnings on evaluation_v6.py under host Python 3.15. A Dev Container configuration was added for the backend's Python 3.12 environment. Individual VS Code warning messages were unavailable in the accessible tree. Editor reconnection was not verified.
- Docker logs were checked for startup, exceptions and upstream error markers. Both startup markers were present and the inspected logs had zero matching errors. The backend readiness endpoint returned ready and the frontend served a DENY framing header.
- Git reported Shopora as untracked under the parent repository. There was no tracked Shopora baseline for a diff.
- A bare host Python 3.15 test run was blocked by missing pytest. The Docker test runner uses Python 3.12.

## Remaining work

Catalogue retrieval uses TF-IDF, a small alias list, and live price and stock filters. Learned embeddings, retrieval benchmarking, broad evaluation coverage, a full storefront redesign, job resumption, persistent provider quotas, and internet-facing hardening remain open. Live SMTP was unverified. The local deployment is suitable for exercising the verified workflows, and broader V10 acceptance remains open.

The environment sample contained credential-shaped values that appeared in an inspection tool result. They were removed from the sample. The active .env was not printed or edited. If the sample values were ever valid, treat them as exposed.

## Single-origin cloud readiness

| Item | Observed status |
| --- | --- |
| Provider and plan | Render Blueprint prepared for one 1c-2g service, 1 GB disk, estimated USD 25.25/month before extras |
| Public frontend | https://girishmasajjarao.github.io/Shopora/ portfolio preview |
| Public full-stack URL and database | Hosting authorization pending. No provider URL or cloud disk has been created. |
| Cloud packaging | Local Linux amd64 image builds at about 3.36 GB reported size. Two passing resource-capped smoke runs measured 433?689 MiB peak container memory. The Blueprint passed Render?s published JSON Schema. |
| Application and data | Disposable cloud image served storefront, 308 products across 15 departments, assets, readiness and protected administrative routes. Reports remained available after restarting the service with the same disposable database. |
| Authentication and OTP | Synthetic administrator and customer login and authorization exercised. OTP delivery from the hosting provider awaits secure provisioning. |
| Quality Lab | 25 API, 6 Pytest, 6 offline Promptfoo and 12 Playwright cases passed through the cloud image. PDF, CSV, Excel and JSON downloads passed with an administrator token. |
| Live Gemini, RAG and model judges | Code and dependencies are retained. Genuine hosted customer/admin responses, DeepEval and Ragas were blocked on cloud provisioning and a provider key. |
| Local regression | Local Docker build and nine workspace checks passed. The first constrained smoke hit an HTTP polling timeout. The subsequent full smoke passed. |
| Security | Cloud startup validates secrets and data path, requires OTP, and limits email and live AI requests. All tests used temporary data. |

The release includes the Render Blueprint, Docker stages and build allowlist, application guards, packaged smoke verifier, CI and deployment documents. The existing Pages and Offline tests workflows provide the hosted CI results. [GitHub Actions](https://github.com/GirishmaSajjarao/Shopora/actions)

The owner needs to approve the estimated plan and authorize the Render workspace before applying the Blueprint and entering secrets. The public full-stack URL will be verified after Render assigns it. [Cloud deployment](CLOUD_DEPLOYMENT.md) ? [Production variables](PRODUCTION_ENVIRONMENT.md)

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

V2 acceptance evidence is recorded under the deployment checkpoint. [V2 architecture](SHOPORA_V2_ARCHITECTURE.md)

## V2 production verification

The application commit is `cf30546`. The first V2 deployment was `dep-dcc6moec6qcc73a7ced0` on the existing Render Free service. The public health and readiness endpoints confirmed a healthy, persistent PostgreSQL deployment. All 100 local tests passed. The feature branch and main passed Offline tests, including PostgreSQL, Docker, Promptfoo, and Playwright. The public catalogue returned 308 products across 15 departments. [Application](https://shopora-0xlw.onrender.com/) · [Main CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48156565793)

A synthetic customer redeemed a delivered Brevo OTP. One failed simulated payment returned a repeatable receipt, and one successful simulated UPI payment captured INR 91,998.00. Groq selected `get_order_details` and `create_refund_request` in 9.32 seconds. The server proposed INR 45,999.00 for one damaged item and required administrator approval. The acceptance test exercised stale approval rejection, customer approval denial, partial refund, a separate rejected proposal, the final full refund, retry protection, the customer refund receipt, the audit trail, and Brevo delivery of a refund update.

The public Quality Lab submitted a real DeepEval job. Both hosted reports appeared in the browser with execution links. JSON, PDF, Excel, and CSV exports were checked through the public API, and both CSVs were downloaded from the browser. [DeepEval run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48157245646) · [Ragas run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48157665534)

The production worker uses the hourly GitHub schedule. Acceptance jobs were launched by authenticated dispatch. Interrupted claim recovery passed in automated tests. A hosted job was not intentionally interrupted. The demonstration ledger does not transfer money. Evidence uploads, replacement fulfillment, fee and discount adjustments, hybrid policy retrieval, advanced refund analytics, and per-stage notifications remain outside the verified release.

The final same-commit redeploy `dep-dcc6roafngtc73dmtaa0` preserved the pre-deployment authenticated session and matched row fingerprints across 12 production tables, including customer accounts, payments, refund decisions and transactions, agent sessions and tool audit, evaluation jobs, and QA reports. Both cloud reports exported after the restart. A live mobile browser verified customer login and the Returns Center. Separate synthetic requests verified both Groq chatbots and the wishlist. Render telemetry recorded a peak of 78.3 MiB over the sampled 15-minute interval.

## V2.1 production acceptance

Application commit `abcbb42` went live as Render deployment `dep-dccese942hec73eed12g`. Health returned `ok` with mock mode and ephemeral storage both disabled. Readiness returned `ready`. The migration rehearsal preserved prior V2 orders, refund transactions, and QA reports in an isolated Neon schema. [Public service](https://shopora-0xlw.onrender.com/) · [Feature CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48165148607) · [Main CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48240178073)

- Workspace Pytest passed 103 checks. CI also passed 22 isolated backend checks, 25 API checks, 6 Promptfoo cases, 12 browser checks, and PostgreSQL restart coverage. The full and lite Docker smoke runs peaked at 439 MiB and 73 MiB respectively.
- Chromium verified public desktop and mobile paths. All 312 WebP assets returned valid bytes for the 308-product catalogue across 15 departments. Live checks exercised price filtering, keyboard search, OTP redemption, customer and administrator login, wishlist, and both Groq chatbots.
- The discounted, taxed express test reconciled a partial refund of INR 41,295.60. It verified malformed evidence, unauthenticated and cross-account access rejection, private administrator evidence download, updated approval fingerprints, customer approval denial, stale approval rejection, exact replay protection, and replacement approval, shipment, and delivery.
- A separate synthetic order verified an idempotent failed payment, rejected refund, full approval-gated cancellation, exact refund balance, and stock restoration.
- Hosted Groq retrieved a versioned shipping policy citation and retained a two-turn owner-scoped session. Administrator telemetry showed the actual selected tool and token count. The hosted classifier flagged the high-value proposal and produced no flags for the low-value cancellation.
- Brevo confirmed delivery of payment confirmation, refund request, additional information, approval, rejection, simulated refund completion, and all four replacement stages. The actual completion message contained the unique request and transaction IDs, INR 41,295.60, refund state, product name, and simulation language.
- A real GitHub run was cancelled after claiming a deterministic job. The job's five-minute lease expired naturally. A second runner recovered the same job and published report 26, scoring Tool Correctness 1.0 with zero Groq requests. A second enqueue while the slot was held returned HTTP 409. The administrator browser displayed the recovered report and downloaded its CSV. [Interrupted run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48240232305) · [Recovered run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48240981064)

The fresh DeepEval risk report 27 and Ragas answer correctness report 28 executed on standard GitHub-hosted runners. The laptop evaluation-worker process count was zero. Groq was used for both reports, and Ragas also used FastEmbed. JSON, Excel, PDF and CSV exports passed. Render remained on Free with a sampled 15-minute production peak of 79 MiB. No paid resources were enabled. [DeepEval](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48241124558) · [Ragas](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48241329897)

The trusted worker passed a separate retry-ceiling test with a synthetic record representing an already expired second claim. It marked the record failed, cleared the lease and produced no third claim or report. [Retry-ceiling run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48241504214)

The final same-commit production redeploy `dep-dccf1ptbedkc73dvqjog` matched all row fingerprints across 19 PostgreSQL tables. The original session remained authorized and reports 26, 27 and 28 exported after restart. The runtime release tag is `shopora-v2.1-complete` at `abcbb42`. [Release tag](https://github.com/GirishmaSajjarao/Shopora/tree/shopora-v2.1-complete)

## Shopora V2.2 acceptance

The runtime commit `471ee7d` passed feature-branch and main GitHub Actions. Render brought deployment `dep-dccg0pk9v7es73alo6a0` live with healthy and ready responses. Main CI ran 107 workspace Pytest cases, 22 isolated backend cases, 25 API cases, six Promptfoo checks, and 12 packaged browser checks. The broader Chromium storefront suite covered eight viewport widths, actual account navigation and editing, a private PDF download, and delayed chat responses. Full and Render Free container smoke tests peaked at 452 and 75 MiB. The existing PostgreSQL migration was rehearsed in a disposable Neon schema with prior orders, refund ledger and Quality Lab reports. [Feature CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48249832065) · [Main CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48250669496)

Live Chromium switched from administrator to customer, verified isolated Groq chats, cleared and opened fresh chats, and rendered the new mobile account profile. Hosted synthetic checks exercised private addresses, consented history, the in-app inbox, product subscriptions, administrator support replies, a product-restricted coupon, tracking, the simulated PDF receipt, verified review moderation, exact refund approval, and resumption of the persistent refund agent.

A same-commit restart `dep-dccg44s0916s73flrgug` matched all 31 production table fingerprints and preserved the pre-restart admin session and reports 29 and 30. Both framework reports exported as PDF, Excel, CSV and JSON. DeepEval Tool Correctness scored 1.00 on EV-52 with zero model requests. Ragas Answer Correctness scored 1.00 on EV-01 using Groq and FastEmbed. Both used independent GitHub-hosted workers with no local evaluation worker. [DeepEval](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48250773501) · [Ragas](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48250923713)

Brevo accepted a new uniquely labeled synthetic diagnostic and returned HTTP 201 with a message ID. Recipient-specific delivery events for the diagnostic and two OTP tests were unavailable during observation. The authenticated production checks therefore used newly provisioned, named synthetic fixtures. The automated suite verified single-use recovery, email-change verification, and session revocation with captured mail. Live OTP and password-recovery delivery were pending at that checkpoint and passed in the subsequent Quality Lab release. The V2.1 rollback tag is preserved.

## Quality Lab and V2.2 stable acceptance

The previous capabilities endpoint reported the six lightweight-image exclusions directly to the cards. The independent queue only accepted DeepEval and Ragas and lived behind a separate form. The cards now use the execution-capability map and create durable remote jobs. Two additional production issues were found and corrected. The PDF exporter now accepts missing model-judge metadata on native suite reports, and live assertions use the configured provider instead of imposing Gemini. The Playwright worker is pinned to Ubuntu 24.04 after its Chromium installer rejected Ubuntu 26.04.

The real public browser submitted every card. The laptop evaluation worker count was zero. For acceptance, the authorized GitHub API dispatched the exact job IDs created by the browser. Ordinary automatic pickup remains hourly, with possible GitHub scheduling delays. The deployment has no scoped Render dispatch credential.

| Card | Execution | Report | Actual outcome |
| --- | --- | --- | --- |
| Smoke | Render | 31 | 3/3 passed |
| API regression | Render | 32 | 25/25 passed |
| Live AI assertions | Render with Groq | 33 | 5/5 passed |
| Promptfoo offline | GitHub Actions | 34 | 6/6 passed with the pinned CLI and zero model requests. [Run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48255770042) |
| DeepEval | GitHub Actions | 36 | Faithfulness 1.00, 1/1 passed. [Run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48267653631) |
| Ragas | GitHub Actions | 37 | Answer Correctness 1.00 with FastEmbed, 1/1 passed. [Run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48267911652) |
| Playwright | GitHub Actions | 38 | Same job recovered on attempt two, 12/12 passed. [Run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48268943449) |
| Pytest | GitHub Actions | 39 | 6/6 bundled integration checks passed. [Run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48269201492) |
| Promptfoo live | GitHub Actions with Groq | 40 | 4/4 passed. Original failed report 35 remains in history. [Run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48269330828) |

All nine reports exported as PDF, Excel, CSV and JSON. Main runtime `380284e` and worker workflow `ca853af` were tested independently. The exact-runtime redeploy `dep-dcchqguc6qcc73dq0cgg` matched 32 PostgreSQL table fingerprints and retained prior sessions, reports and all cloud job states. Brevo delivered the real synthetic registration OTP and password recovery code. Recovery accepted its token once and revoked the prior session. The branch CI ran 110 Pytest cases and the networkless adapter tests. The Render Free image smoke test peaked at 75 MiB. No paid service was enabled. [Runtime feature CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48267847962) · [Runtime main CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48268829392) · [Runner-pin CI](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48268887638)

## Shopora V2.3 Report Center verification

Initial local validation passed 111 Pytest tests. Chromium passed the storefront and Quality Lab regression, including all four individual download formats, ZIP download, archive restoration and eight viewport widths. Production verification is tracked in the V2.3 deployment record.

- Release candidate 02b1ac88878a7f40467f877894ed17fa3eb40e18 passed Linux CI, including PostgreSQL commerce and restart checks, Docker Compose, full and Render Free builds, framework controls, Chromium and the Pages subdirectory tests. The initial branch failure was traced to the Pages asset allowlist and corrected before merging. [Passing feature workflow](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48278492358)
- The V2.2 to V2.3 migration rehearsal used a disposable Neon schema. It indexed the seeded QA report while preserving its data fingerprint, both seeded orders and the three refund transactions. The isolated smoke also passed customer account and chat checks.
- Before the rollout, read-only production verification recorded 40 original QA reports, 38 evaluation jobs, 308 products, 22 users, 10 orders and 9 refund requests.

- Authenticated production Chromium verified table, card and metric-folder views, search, combined environment filtering, sorting, pagination, report previews, all four exports, ZIP, comparison and analytics. DeepEval reports 26 and 29 compared successfully. A mixed DeepEval and Ragas selection produced the configuration warning. The browser switched themes and fit a 390 px viewport.
- The production evidence audit matched all 40 original QA reports by ID and content hash. The browser added direct Render smoke report 41. Independent GitHub-hosted DeepEval 3.7.8 published report 42 for the deterministic Tool Correctness case EV-52. It passed with a recorded score of 1.0 and used no live model quota. [Cloud execution](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48279693803)
- The same-commit Render redeploy dep-dccima5bedkc73ebshm0 preserved all 42 reports, 42 report summaries, the administrator annotation, the existing authenticated session, and the checked commerce and account tables. Health and readiness passed on persistent PostgreSQL. [Public application](https://shopora-0xlw.onrender.com/)
- The Pages workflow passed and the public preview and Report Center script returned HTTP 200. [Pages workflow](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48279458712) ? [Public preview](https://girishmasajjarao.github.io/Shopora/)
- The Render plan remained Free. No paid service was enabled. Scheduled cloud dispatch remains hourly because the optional immediate-dispatch token is absent.

The main branch workflow passed for the deployed commit. The stable tag shopora-v2.3-quality-lab-stable identifies that exact tested runtime. [Main workflow](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48279458749)

## Premium management deployment

See the [premium management validation](PREMIUM_MANAGEMENT_VALIDATION.md) for the synthetic wrong-item return, Brevo delivery, exact simulated settlement, customer account controls and audited persistence.
