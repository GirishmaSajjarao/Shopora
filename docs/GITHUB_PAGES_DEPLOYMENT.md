# GitHub Pages deployment

The project site is [Shopora](https://girishmasajjarao.github.io/Shopora/). Its storefront, fonts, images, and static JSON resolve relative to the document or stylesheet. API requests are configured separately.

The existing Pages workflow builds a public artifact with `python scripts/build_pages.py _site`. The script seeds a temporary SQLite database, selects public catalogue fields, and copies only storefront assets. It uses no live database, customer records, QA history, or credentials. Pages Settings uses GitHub Actions as the publishing source. A push to main or the workflow?s manual trigger publishes the artifact.

The default Pages configuration uses portfolio preview. Cart, wishlist, theme, and recently viewed selections stay in browser storage. With a healthy hosted backend, the storefront uses its real API. Set the GitHub Actions repository variable `SHOPORA_API_ORIGIN` to the backend's HTTPS origin and rerun Pages. The origin is public. Set any provider and administrator secrets on the backend host.

Run the subdirectory regression in the CI backend image with network access disabled.

```powershell
docker run --rm --network none --mount "type=bind,src=$PWD,dst=/workspace,readonly" shopora-ci-backend python /workspace/scripts/test_pages_preview.py
```
