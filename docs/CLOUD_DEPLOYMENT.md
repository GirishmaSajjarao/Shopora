# Shopora cloud deployment

The optional paid full-stack service is a single Render Docker Web Service. The cloud image serves the existing storefront and FastAPI from one HTTPS origin. A mounted SQLite disk retains accounts, orders and QA reports. GitHub Pages remains available as a separate portfolio preview.

| Setting | Planned value |
| --- | --- |
| Repository and branch | GirishmaSajjarao/Shopora, main |
| Blueprint | render-paid.yaml at the repository root. Select this file explicitly. |
| Build context and Dockerfile | Repository root and backend/Dockerfile |
| Runtime | One Uvicorn process with Python 3.12, Node.js 22, Chromium, and the existing evaluation dependencies |
| Compute | Render 1c-2g, a starting point of one CPU and 2 GB RAM |
| Disk and health | 1 GB disk at /data, health check at /api/ready |
| Cost | USD 25 per month compute plus USD 0.25 per month for the disk, before tax, excess usage, and Gemini charges |

The estimate uses published rates. Monitor memory during genuine DeepEval and Ragas batches before deciding whether a larger instance is needed. [Render pricing](https://render.com/pricing?sid=14a59a34-8dc1-4289-be9b-09894852e93b) ? [Compute plans](https://render.com/docs/compute-plans)

Railway Hobby supports persistent volumes but requires an HTTPS email provider. Railway Pro permits SMTP and starts at USD 20 per month with usage-based overages, so the total depends on actual runtime consumption. Render's free web service lacks persistent disks and blocks Gmail SMTP. Cloud Run's default writable filesystem is ephemeral. A Cloud Run deployment would require a different persistence design and explicit handling of background evaluation jobs. Render preserves the SQLite and Gmail architecture with a predictable baseline. [Railway pricing](https://docs.railway.com/pricing/plans) ? [Railway SMTP](https://docs.railway.com/networking/outbound-networking) ? [Render free limits](https://render.com/docs/free) ? [Cloud Run runtime contract](https://docs.cloud.google.com/run/docs/container-contract)

## Provisioning checkpoint

The paid option requires explicit billing approval. Use Render **New > Blueprint**, connect GirishmaSajjarao/Shopora on main, select render-paid.yaml as the Blueprint path, and review the paid service and disk. The owner must supply the variables marked `sync: false` in Render's protected setup form. Render generates the JWT secret. Set a workspace spend limit for build pipeline overages if needed. [Production environment](PRODUCTION_ENVIRONMENT.md) ? [Render Blueprint reference](https://render.com/docs/blueprint-spec)

After provisioning, wait for `/api/ready` at the HTTPS domain Render assigns. Verify outbound SMTP on 587 and complete one synthetic customer registration, then verify administrator login, checkout records, bounded Gemini calls, Quality Lab and its reports. Verify persistence across an approved redeploy. Use the Render URL as the full-stack site once those checks pass. For an optional connection from GitHub Pages, add the Pages origin to the backend CORS list, set the GitHub Actions variable `SHOPORA_API_ORIGIN` to the actual Render origin, and rerun Pages.

Render documents a 120-minute build limit and a 16 GB build disk limit. The service needs a single instance because it uses SQLite and an in-process evaluator. Evaluation jobs return a job ID and are polled by the browser. Redeploys can interrupt running jobs. [Build limits](https://render.com/docs/build-pipeline) ? [Web services](https://render.com/docs/web-services)
