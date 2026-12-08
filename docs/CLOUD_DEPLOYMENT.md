# Cloud backend deployment

Shopora uses FastAPI with SQLite and runs Chromium and the evaluation frameworks in the backend image. A hosted deployment needs a single writable SQLite disk and a single Uvicorn worker. The container listens on the platform's `PORT`, with 8000 as the local default. The health check should use `/api/ready`.

1. In Render, connect the Shopora repository and create a Docker Web Service from `main`. Set the root directory to `backend`, Dockerfile to `./Dockerfile`, and health check path to `/api/ready`.
2. If you approve a plan that supports a persistent disk, mount it at `/data` and ensure the container's `shopora` user can write there. Choose a single instance. An ephemeral disk is unsuitable for persistent accounts, orders, and QA history. [Render persistent disks](https://render.com/docs/disks)
3. Set `SHOPORA_CLOUD=1`, `DATABASE_URL=sqlite:////data/shopora.db`, and `CORS_ORIGINS=https://girishmasajjarao.github.io`. Set a new JWT secret of at least 32 characters, an administrator email, and a unique administrator password of at least 12 characters in the hosting dashboard.
4. Enable email verification and configure SMTP credentials. Confirm SMTP egress from the selected service before testing OTP. Configure the Gemini model, key, pacing, and a bounded request budget before enabling live AI.
5. Deploy and verify the HTTPS readiness endpoint, browser CORS, registration and OTP delivery, administrator access, shopping, and the intended AI provider. Set the GitHub repository Actions variable `SHOPORA_API_ORIGIN` to the observed HTTPS service origin. Rerun Pages and verify the live frontend against it.

SQLite seeds demo products on first start. Use the documented SQLite backup and restore procedure for an existing deployment. Avoid copying a live WAL database or committing any snapshots. [Deployment and backups](DEPLOYMENT_GUIDE.md)

The public storefront uses preview mode until a healthy backend origin is configured. Render account setup and persistent storage require the owner's authorization. [Render Web Services](https://render.com/docs/web-services)
