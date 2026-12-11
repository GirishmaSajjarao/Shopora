# Troubleshooting

For unexpected Promptfoo results, run the offline suite. A normal failed assertion can return exit code 100 and populate an error message. The adapter uses the report grade and verified failure reason.

For editor import diagnostics, select Python 3.12 with the project development dependencies or use the backend container. Docker runs Python 3.12. The local Python 3.15 interpreter does not reflect container dependency availability.

If Docker reports a Windows paging-file error while invoking its registry credential helper, try building each service separately before recreating the services.


## VS Code dependencies

From the shopora folder, run docker compose build backend, then open that folder in VS Code and choose Dev Containers: Reopen in Container. The supplied .devcontainer configuration uses the built backend image with Python 3.12 and the real framework dependencies. It starts a separate editor container and leaves the Compose database volume out of the editor container.

## Render

Read the service deploy logs first. A crash mentioning `/data` on the Free instance means the persistent storage mode was selected. Set `ALLOW_EPHEMERAL_DB=1` and `DATABASE_URL=sqlite:////tmp/shopora.db` directly on the existing service. The current code accepts `true` as well. Keep the health check at `/api/ready` and use the deployment log to confirm Uvicorn starts on Render's `PORT`.

For Free OTP delivery, verify the configured HTTPS provider, sender address, API key, and provider delivery log. Gmail SMTP is available to local Docker and paid deployments with SMTP egress. For browser QA, use the full image, which includes Chromium. [Render Free settings](RENDER_FREE_DEPLOYMENT.md) ? [Paid profile settings](PRODUCTION_ENVIRONMENT.md)

For queued evaluations, check the GitHub Actions schedule and the main-only environment. An expired runner lease is retried once. Failed notification attempts can be retried from the administrator API.

## Current return path

For a delivered order with a recorded payment, open the order details and use **Request a return**. Select items, preview the simulated refund and submit for approval. Use the pending request to attach private evidence where applicable. An order without a recorded payment uses the legacy review path.
