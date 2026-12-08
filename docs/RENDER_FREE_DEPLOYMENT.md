# Deploy Shopora on Render Free

Render Free supplies 512 MB RAM and 0.1 CPU, has no persistent disk, and blocks outbound SMTP on port 587. The Free image serves the storefront and FastAPI from the same HTTPS origin. It uses one Uvicorn worker and temporary SQLite. **Accounts, carts, orders and Quality Lab reports can be lost on spin-down, restart or redeployment. Use synthetic demo data.** [Render Free limitations](https://render.com/docs/free)

## Update the existing service

The existing Shopora service has its own environment settings. Its dashboard configuration must be updated directly when it is managed outside the Blueprint.

1. Open the existing Shopora service in Render. Under **Settings**, confirm the instance type is **Free**, the branch is **main**, the runtime is **Docker**, the Dockerfile path is `./backend/Dockerfile`, and the build context is the repository root `.`. Clear any custom Docker Command override so the image can bind to `0.0.0.0:$PORT`. Set the health check path to `/api/ready`.
2. Verify a sender with Resend or Brevo and create an email API key. With Resend, verify a domain you control to send OTP to other users. The test sender `onboarding@resend.dev` can only send to the email on your Resend account. With Brevo, verify and authenticate the sender domain and select a registered sender. Enter the key directly in Render. [Resend domain verification](https://resend.com/docs/dashboard/domains/introduction) · [Resend test sender](https://resend.com/docs/knowledge-base/403-error-resend-dev-domain) · [Brevo sender setup](https://help.brevo.com/hc/en-us/articles/208836149-Create-a-new-sender)
3. Open **Environment**, update the settings below, then choose **Save, rebuild, and deploy**. If saving without deploying, use **Manual Deploy > Deploy latest commit**. Render supplies Docker build arguments from matching environment variables, so rebuilding applies `SHOPORA_IMAGE_PROFILE`. [Render environment variables](https://render.com/docs/configure-environment-variables) · [Docker on Render](https://render.com/docs/docker)

| Variable | Value or action |
| --- | --- |
| `DATABASE_URL` | `sqlite:////tmp/shopora.db` |
| `ALLOW_EPHEMERAL_DB` | `1` (also accepts `true`) |
| `SHOPORA_IMAGE_PROFILE` | `lite` |
| `EMAIL_PROVIDER` | `resend` or `brevo`, matching your account |
| `EMAIL_FROM` | Verified sender email address, without a display name |
| `RESEND_API_KEY` | **Private.** Set for Resend. |
| `BREVO_API_KEY` | **Private.** Set for Brevo. |
| `EMAIL_VERIFICATION_REQUIRED` | `true` |
| `JWT_SECRET` | **Private.** Keep the existing strong random secret of at least 32 characters. |
| `ADMIN_EMAIL` | **Private.** Your production administrator email. |
| `ADMIN_PASSWORD` | **Private.** A unique password of at least 12 characters. |
| `MOCK_MODE` | `false` |
| `GEMINI_API_KEY` | **Private.** Your Gemini API key. |
| `GEMINI_MODEL` | Model ID enabled for that key. |
| `GEMINI_DAILY_REQUEST_BUDGET` | Positive integer within your quota, for example `25`. The in-process counter resets on restart. |
| `GEMINI_INTERVAL_SECONDS` | `8` |
| `CORS_ORIGINS` | Leave unset for the same-origin storefront. |
| `PORT` | Use the value supplied by Render. |
| `SHOPORA_CLOUD`, `SHOPORA_STOREFRONT_DIR` | The cloud image sets `1` and `/app/storefront`. |
| `SHOPORA_LIMITED_EVAL` | The Free image sets `1`. |

Open the assigned Render URL. Check `/api/health` for `status: ok`, `mock_mode: false`, and `ephemeral_database: true`, and `/api/ready` for `status: ready`. Register a synthetic shopper you control. Confirm login requires verification, receive and redeem the OTP, and check the catalogue, shopping flow, one Gemini reply, administrator login, and Quality Lab reports. Check Render and provider delivery logs if the email does not arrive. Keep credentials and verification codes private.

The Free image supports API assertions, smoke tests, reports and the Gemini-backed assertion suite. DeepEval, Ragas, Promptfoo, Pytest and Chromium suites require the full image. Local Docker Compose keeps full evaluation support and its SQLite volume. The separate [paid Blueprint](../render-paid.yaml) uses the full image and `/data/shopora.db`. That option requires explicit billing approval. Neon offers a free PostgreSQL plan. Shopora would need a database driver, migrations, and tests for its SQLite-specific DDL, WAL and schema introspection, upserts, generated IDs, JSON updates, and concurrency before it could use that plan. The demo uses temporary SQLite. [Neon plans](https://neon.com/pricing)

The [GitHub Pages preview](https://girishmasajjarao.github.io/Shopora/) continues to run independently. To connect Pages to the hosted API later, set Render `CORS_ORIGINS=https://girishmasajjarao.github.io` and the GitHub Actions repository variable `SHOPORA_API_ORIGIN` to the actual Render HTTPS origin, then rerun Pages.
