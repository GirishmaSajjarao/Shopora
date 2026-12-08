# Deployment validation

The original Pages HTML returned HTTP 200. Its linked domain-root stylesheet returned HTTP 404 because the project is hosted at /Shopora/. Root-relative JavaScript, JSON, images and fonts used the same incorrect prefix. The original frontend also expected an API at the site origin.

The corrected package uses document-relative HTML and JavaScript assets, stylesheet-relative fonts and backgrounds, and an isolated demo catalogue export. It supports a browser-local cart and wishlist in preview and restores live actions after a configured HTTPS backend passes readiness.

[Pages workflow and preview](GITHUB_PAGES_DEPLOYMENT.md) ? [Image audit](IMAGE_AUDIT_REPORT.md) ? [Remaining cloud setup](CLOUD_DEPLOYMENT.md)

## Release checks

- Python compilation and JavaScript syntax passed.
- Compose validation and both container image builds passed. A disposable cloud-mode container passed readiness on port 9010 and CORS preflight for the Pages origin.
- The generated catalogue contained 308 seeded products. Chromium loaded the Pages artifact under /Shopora/ on desktop and mobile and passed catalogue, image, gallery, wishlist, cart and unavailable-assistant checks. There were no API calls or failed resources in preview.

The public Pages and Offline tests workflow conclusions are recorded in the repository Actions history. [Pages workflow](https://github.com/GirishmaSajjarao/Shopora/actions/workflows/static.yml) ? [Offline tests](https://github.com/GirishmaSajjarao/Shopora/actions/workflows/ci.yml)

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

The table above records the earlier paid-profile planning checkpoint. The existing service uses Render Free. [Cloud deployment](CLOUD_DEPLOYMENT.md) ? [Production variables](PRODUCTION_ENVIRONMENT.md)

## Render Free revision

The existing Free service was configured with a database path under /data, which requires a disk. The Free profile explicitly uses /tmp and HTTPS email delivery. Earlier full-image measurements and results above refer to the paid profile. The Free image omits the dependencies used by the heaviest suites and is tested separately under 512 MiB and 0.1 CPU in GitHub Actions. For the earlier revision, the Free container passed 25 API assertions and the SQLite restart smoke at 71 MiB peak memory. The existing Render service was separately found to have no storage-mode, database-URL or lite-image overrides. Those service settings and the health check were updated through the authenticated Render API and CLI. Hosted startup and mail delivery are tracked in the deployment checkpoint. See the [Render Free runbook](RENDER_FREE_DEPLOYMENT.md) and [Offline tests results](https://github.com/GirishmaSajjarao/Shopora/actions/workflows/ci.yml).
