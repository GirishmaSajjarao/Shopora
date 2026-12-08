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
