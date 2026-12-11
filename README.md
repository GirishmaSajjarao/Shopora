# Shopora

Shopora is an AI-assisted e-commerce demo with a customer storefront, a separate administration workspace, and a Quality Lab for testing the application and its AI responses. It runs locally with Docker Compose. Checkout simulates payment.

## Run on Windows with PowerShell

Start Docker Desktop, then open PowerShell in the project folder.

```powershell
Set-Location 'C:\Users\sgiri\Downloads\Shopora_Project\shopora'
```

For a fresh setup, create the local environment file. Existing installations can use their current `.env`.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Before starting a fresh installation, set a unique `JWT_SECRET` and administrator password in `.env`. Configure SMTP to receive registration verification codes. The sample starts with Gemini mock mode enabled. Keep credentials in the local environment file.

```powershell
docker compose config --quiet
docker compose up -d --wait
docker compose ps
Invoke-RestMethod http://localhost:8000/api/ready
```

| Page | Address |
| --- | --- |
| Storefront and administrator sign-in | [localhost:8080](http://localhost:8080) |
| Interactive API documentation | [localhost:8000/docs](http://localhost:8000/docs) |
| API health | [localhost:8000/api/health](http://localhost:8000/api/health) |
| Database readiness | [localhost:8000/api/ready](http://localhost:8000/api/ready) |

After editing the code, rebuild the affected service and restart it with Compose. The following commands rebuild both services. To stop Shopora while retaining SQLite data, use `docker compose stop`.

```powershell
docker compose build backend
docker compose build frontend
docker compose up -d --wait
```

## Features

- **Storefront:** Search with keyboard-accessible suggestions, shareable product and filtered catalogue URLs, product comparison, recently viewed items, galleries where available, and light and dark themes.
- **Shopping:** Email verification, wishlist, cart, staged simulated checkout, and order history.
- **AI assistants:** Customer shopping assistance grounded in catalogue records and a separate administrator assistant for operational questions.
- **Administration:** Inventory and order views, store metrics from SQLite, provider usage, and protected access to Quality Lab.
- **Quality Lab:** Smoke checks, API regression, Pytest, Playwright, offline and live Promptfoo, DeepEval, Ragas, and live Gemini assertions. Reports export as PDF, CSV, Excel, and JSON.

The audited demo catalogue has 308 products across 15 departments and 308 distinct local primary images. Product photography is illustrative. [Image audit](docs/IMAGE_AUDIT_REPORT.md)

## Configuration

| Setting | Purpose |
| --- | --- |
| `JWT_SECRET`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Configure token signing and the administrator account for a fresh database |
| `EMAIL_VERIFICATION_REQUIRED`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | Configure registration verification and SMTP delivery |
| `MOCK_MODE` | Use local mock assistant responses or enable live Gemini |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Configure the live Gemini provider with `MOCK_MODE=false` |
| `GEMINI_INTERVAL_SECONDS`, `GEMINI_DAILY_REQUEST_BUDGET` | Configure provider pacing and the optional request budget |

Use the offline Promptfoo suite to check assertion handling without spending Gemini quota. Live model evaluations use the configured provider. [Testing guide](docs/TESTING_GUIDE.md)

## Project layout

| Path | Purpose |
| --- | --- |
| `frontend/` | Nginx storefront, client interactions, local imagery, admin and Quality Lab UI |
| `backend/` | FastAPI routes, SQLite operations, authentication, AI assistants and evaluation adapters |
| `scripts/` | Image generation pipeline, image audit, and browser verification |
| `tests/` and `backend/offline_tests/` | Automated regression checks |
| `artifacts/ui/` | Desktop and mobile screenshots captured during browser verification |

The Compose backend uses the named `shopora_data` volume at `/data`. Keep that volume to retain the catalogue, accounts, orders, and QA history. [Architecture](docs/ARCHITECTURE.md) ? [Deployment and backups](docs/DEPLOYMENT_GUIDE.md)

## Verification and documentation

The latest storefront browser run verified the shopping and administration workflows, shareable URLs, all four Quality Lab export formats, and eight viewport widths. Browser checkout and OTP tests use disposable data and local email capture. The saved validation report records which live provider checks ran.

- [Testing guide](docs/TESTING_GUIDE.md) ? [UI testing and screenshots](docs/UI_TESTING_REPORT.md) ? [Validation report](docs/FINAL_VALIDATION_REPORT.md)
- [API documentation](docs/API_DOCUMENTATION.md) ? [Frontend architecture](docs/FRONTEND_ARCHITECTURE.md) ? [Design system](docs/UI_UX_DESIGN_SYSTEM.md)
- [Security](docs/SECURITY.md) ? [Troubleshooting](docs/TROUBLESHOOTING.md) ? [Changelog](docs/CHANGELOG.md)

Shopora targets local demonstration and development. Review the deployment and security guides before exposing it publicly.

Version history is in [docs/versions](docs/versions/). Local SQLite backup snapshots are in `backups/`.


## Public website

[Shopora on GitHub Pages](https://girishmasajjarao.github.io/Shopora/) uses the same storefront and ships a catalogue exported from a disposable demo database. The public preview supports browsing, search, product galleries, comparisons, a local wishlist and a local demo cart. Accounts, checkout, AI and administration become available after a real HTTPS backend is configured and ready.

[GitHub Pages deployment](docs/GITHUB_PAGES_DEPLOYMENT.md) ? [Cloud backend deployment](docs/CLOUD_DEPLOYMENT.md) ? [Deployment validation](docs/DEPLOYMENT_VALIDATION_REPORT.md)

## Full-stack cloud service

The live Render Free storefront and API use Neon PostgreSQL, Brevo email verification, and Groq chat. Quality Lab queues DeepEval and Ragas on a local worker. Returns use an administrator-approved simulated refund. [Open Shopora on Render](https://shopora-0xlw.onrender.com/) The public GitHub Pages site remains a portfolio preview. [Render Free setup](docs/RENDER_FREE_DEPLOYMENT.md) [Cloud setup](docs/CLOUD_DEPLOYMENT.md) ? [Deployment progress](docs/DEPLOYMENT_PROGRESS.md)

[AI evaluation architecture](docs/AI_EVALUATION_ARCHITECTURE.md) · [DeepEval validation](docs/DEEPEVAL_VALIDATION_REPORT.md) · [Ragas validation](docs/RAGAS_VALIDATION_REPORT.md)

## Shopora V2

- [Agent and commerce architecture](docs/SHOPORA_V2_ARCHITECTURE.md)
- [Simulated payments](docs/SIMULATED_PAYMENT_GATEWAY.md) · [Refund approvals](docs/HUMAN_APPROVAL_WORKFLOW.md)
- [Independent evaluation worker](docs/CLOUD_EVALUATION_WORKER.md) · [Worker security](docs/CLOUD_WORKER_SECURITY.md)

## V2 production release

Shopora runs on Render Free with Neon PostgreSQL, Groq and Brevo. V2 adds a demonstration payment and refund ledger, a tool-calling returns assistant, administrator approval, and independent DeepEval and Ragas execution on GitHub Actions. The hosted storefront has 308 products across 15 departments. [Live Shopora](https://shopora-0xlw.onrender.com/) · [Production verification and limitations](docs/FINAL_VALIDATION_REPORT.md) · [Cloud worker](docs/CLOUD_EVALUATION_WORKER.md)

## V2.1 return and replacement workflow

The Returns Center supports evidence on eligible damage, defect and wrong-item claims, discounted and taxed refund quotes, simulated replacements, and status for branded Brevo messages. The administrator dashboard includes refund analytics and redacted agent run metrics. [Completion matrix](docs/SHOPORA_V21_COMPLETION_MATRIX.md)

### Demonstration limits

Evidence uses private PostgreSQL storage capped at 24 MiB across this demonstration. Replacements reserve stock and record simulated tracking. The deployment uses the existing free-tier services, and payments, refunds and fulfillment remain simulated. See the final validation report for the verified deployment identifiers and hosted evaluation runs. [Final validation](docs/FINAL_VALIDATION_REPORT.md)

## Shopora V2.2

The customer account center brings together private profiles, order records, saved addresses, security, notifications, returns and support. Regular assistants now open fresh with active-session context. Wishlist and product workflows include comparisons, verified reviews, alerts and simulated coupons. [Architecture](docs/SHOPORA_V22_ARCHITECTURE.md) · [Completion matrix](docs/SHOPORA_V22_COMPLETION_MATRIX.md)

The V2.2 stable release enables all nine Quality Lab cards on the existing Render Free architecture. The production acceptance also verified Brevo registration and recovery. [Stable release](https://github.com/GirishmaSajjarao/Shopora/tree/shopora-v2.2-stable) · [Quality Lab results](docs/FINAL_VALIDATION_REPORT.md)

## Quality Lab Report Center

Administrators can browse evaluation history by framework and metric, search and filter server-side, open individual results, and export PDF, Excel, CSV, JSON or a bounded ZIP. Favorites, tags and archive state belong to each administrator. [Report Center guide](docs/QUALITY_LAB_REPORT_CENTER.md)

## Premium management rollout

Open **My orders** for paged order history and the current return wizard. Administrators can use order summaries, refund operations and the Users & Customers directory. The [order guide](docs/ORDER_MANAGEMENT_CENTER.md), [customer returns guide](docs/CUSTOMER_RETURNS_CENTER.md) and [administrator guide](docs/ADMIN_USER_MANAGEMENT.md) describe the workflows. See the [completion matrix](docs/PREMIUM_MANAGEMENT_MATRIX.md) and [live validation](docs/PREMIUM_MANAGEMENT_VALIDATION.md) for verified scope.
