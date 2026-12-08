# Deployment validation

The original Pages HTML returned HTTP 200. Its linked domain-root stylesheet returned HTTP 404 because the project is hosted at /Shopora/. Root-relative JavaScript, JSON, images and fonts used the same incorrect prefix. The original frontend also expected an API at the site origin.

The corrected package uses document-relative HTML and JavaScript assets, stylesheet-relative fonts and backgrounds, and an isolated demo catalogue export. It supports a browser-local cart and wishlist in preview and restores live actions after a configured HTTPS backend passes readiness.

[Pages workflow and preview](GITHUB_PAGES_DEPLOYMENT.md) ? [Image audit](IMAGE_AUDIT_REPORT.md) ? [Remaining cloud setup](CLOUD_DEPLOYMENT.md)

## Release checks

- Python compilation and JavaScript syntax passed.
- Compose validation and both container image builds passed. A disposable cloud-mode container passed readiness on port 9010 and CORS preflight for the Pages origin.
- The generated catalogue contained 308 seeded products. Chromium loaded the Pages artifact under /Shopora/ on desktop and mobile and passed catalogue, image, gallery, wishlist, cart and unavailable-assistant checks. There were no API calls or failed resources in preview.

The public Pages and Offline tests workflow conclusions are recorded in the repository Actions history. [Pages workflow](https://github.com/GirishmaSajjarao/Shopora/actions/workflows/static.yml) ? [Offline tests](https://github.com/GirishmaSajjarao/Shopora/actions/workflows/ci.yml)
