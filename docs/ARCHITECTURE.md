# Architecture

Nginx serves the static storefront and proxies API calls to the FastAPI service. FastAPI enforces administrator roles and scopes customer reads to the authenticated user. SQLite owns product records, order state, chat history, and QA records. Compose mounts the named data volume at `/data`.

Catalogue retrieval ranks current products using weighted term vectors, name matching, selected aliases, and price and stock filters. The text index caches up to two catalogue versions. Current price and stock come from SQLite on each chat request. Gemini generation runs after the read transaction ends.

The Quality Lab uses a single worker per backend process. DeepEval and Ragas call the shared paced Gemini wrapper. Promptfoo evaluates captured answers through a subprocess. Offline Promptfoo checks use synthetic text and never call Gemini.

## Single-origin cloud service

The cloud image serves the original storefront and FastAPI from one public origin. SQLite resides on a persistent disk and one QA worker serializes evaluations. Browser QA uses the bundled service on loopback. Local Compose selects the runtime stage and keeps Nginx as a separate service. [Cloud deployment](CLOUD_DEPLOYMENT.md)
