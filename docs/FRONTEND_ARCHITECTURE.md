# Shopora frontend architecture

The Nginx frontend retains the static HTML and vanilla JavaScript architecture. The shell in `frontend/index.html` loads the styles and deferred controller in `frontend/assets/`. Nginx serves local assets and proxies `/api/` to FastAPI. Application state, authorization, rate limits and persistence remain in the existing backend.

The catalogue controller uses a shared request and a local in-page catalogue cache. It filters and sorts real product rows and renders up to twenty products per page. The image manifest maps immutable product IDs to local paths and is loaded independently from the catalogue. The manifest avoids a database migration. An unmapped future product receives a neutral local placeholder.

Product cards, details, wishlist, cart and assistant recommendations share catalogue media. Account, checkout, admin and QA actions call their existing endpoints. The comparison dialog reads current catalogue records. QA views group stored runs and expose framework controls, supported cancellation, and report downloads.

The image builder converts reviewed source sheets into WebP with Pillow. The audit script validates the manifest against a live public catalogue or a saved JSON snapshot. The browser script runs against the deployed static assets and real FastAPI routes with an isolated SQLite database.

Catalogue URLs carry the department, keywords, price cap, sort order, availability filter, and page. Product URLs use the numeric product ID. The storefront restores those settings after reload or browser history navigation. Recently viewed product IDs are stored locally in the browser.
