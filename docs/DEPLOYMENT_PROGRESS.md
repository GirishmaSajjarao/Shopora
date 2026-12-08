# Full-stack deployment progress

- Shopora's existing Render Free service reached the container startup stage. Startup failed because the configured SQLite path depended on a mounted disk.
- The Free profile uses an explicit temporary SQLite path, HTTPS email delivery, and a one-worker image. The full Docker profile remains available for local evaluation and disk-backed hosting.
- The existing service needs its Render dashboard settings updated and an email sender verified. Follow the [Render Free runbook](RENDER_FREE_DEPLOYMENT.md) for the rebuild and hosted checks.
- The prior full-image offline smoke passed API regression, Pytest, Promptfoo and Chromium, protected report exports, and report retrieval after an isolated process restart. The [Offline tests workflow](https://github.com/GirishmaSajjarao/Shopora/actions/workflows/ci.yml) runs both cloud profiles for this change.
- The [GitHub Pages portfolio preview](https://girishmasajjarao.github.io/Shopora/) is a separate deployment.
