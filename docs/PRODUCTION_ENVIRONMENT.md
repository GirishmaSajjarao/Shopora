# Production environment

For the Free service, see [Render Free variables](RENDER_FREE_DEPLOYMENT.md#update-the-existing-service). The table below covers the paid persistent profile.

Enter sensitive values in Render's Blueprint setup form or **Service > Environment**. The blueprint sets the non-secret defaults and generates the JWT secret.

| Variable | Production configuration |
| --- | --- |
| `PORT` | Render supplies the port. The image defaults to 8000 locally. |
| `SHOPORA_CLOUD`, `SHOPORA_STOREFRONT_DIR` | The cloud image sets these to 1 and /app/storefront. |
| `DATABASE_URL` | sqlite:////data/shopora.db. The disk must be writable by the image's shopora user. |
| `JWT_SECRET` | Generated in Render. Keep it stable across redeploys to preserve issued sessions. |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Set a production email and a unique password of at least 12 characters. Initialization creates the first account. |
| `EMAIL_VERIFICATION_REQUIRED` | true in the Blueprint. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | smtp.gmail.com, 587, the Gmail sender address, and its app password. |
| `MOCK_MODE` | false for genuine live responses. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Set the key and a model available in the associated Gemini project. |
| `GEMINI_DAILY_REQUEST_BUDGET` | Required positive request budget for live cloud mode. Start with a value within your provider quota. |
| `GEMINI_INTERVAL_SECONDS` | 8 by default. Tune against actual provider quota. |
| `CORS_ORIGINS` | Leave unset for the single-origin service. Optionally set https://girishmasajjarao.github.io to connect Pages. |
| `SHOPORA_BROWSER_URL` | Usually unset. The hosted image tests the same service at loopback on PORT. |

The browser receives the storefront and public deployment metadata. Keep all credentials in protected hosting settings. Production credentials and configuration are separate from local .env.
