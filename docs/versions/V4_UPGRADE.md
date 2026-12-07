# Shopora V4 — Browser automation and offline regression

This is an incremental upgrade from V3. Preserve `.env`, docker-compose.yml and the existing SQLite volume. Do not use `docker compose down -v`.

## Install (Windows PowerShell)

From your original `Shopora_Project\shopora` directory, stop the containers and back up the database and source code. Extract the V4 ZIP to Downloads\Shopora_V4_Automation_Upgrade. Locate the directory that contains backend\browser_v4.py and frontend\index.html. Copy backend, frontend, tests, requirements-dev.txt and this document over the original source files. Do not overwrite `.env` or the Compose file. Rebuild with `docker compose up -d --build` and check `docker compose ps`. The backend image installs Debian Chromium, Playwright and Pytest; first build requires internet and extra disk space. No new API keys required. The browser connects to `http://frontend` on the Compose network, not localhost. If running locally without Docker, set SHOPORA_BROWSER_URL=http://localhost:5173 and CHROMIUM_PATH to the local Chromium executable.

## Website-based QA

Open http://localhost:8080, hard-refresh, sign in as admin and open Quality Lab. Run 3 offline Pytest tests first, then 12 Playwright browser tests. The existing smoke, API and live Gemini assertion suites are retained. Do not start multiple suites at once. Completed jobs refresh the history and reports automatically while the page remains open. Each suite's pass rate is shown separately in the history chart. Export any saved run as PDF, CSV or Excel.

Playwright exercises the actual frontend using temporary verified customer/admin accounts, and cleans up their carts, wishlists and chat records on normal completion. It does not place orders, change stock, send emails, or use Gemini. These browser tests use the original sample AeroBook Laptop and Books category; removing or renaming these fixtures can cause failures. External category photos are blocked during browser testing to avoid depending on a third party; image rendering is not covered. Browser tests share a session; a failed earlier workflow may cause downstream failures. Test status is based on actual assertions, not fabricated results. The isolated offline Pytest subprocess runs three integration test functions against a temporary SQLite database, simulated email and mock model; it receives no production Gemini, SMTP, admin or JWT credentials. Existing live Gemini suite remains quota-consuming. No new environment settings required for standard Docker deployment.

## Verification and limits

Python compile and frontend JS syntax checks passed. Existing regression suite: 3 passed. Isolated Pytest runner: 3 passed, using real JUnit output. Local Chromium launched, but navigation was blocked by the execution environment (ERR_BLOCKED_BY_ADMINISTRATOR); browser suite was not successfully end-to-end verified. The resulting failed checks were recorded, not counted as passes. Docker image build/run, SMTP and Gemini have not been retested for this release. Browser uses a fixed URL and fixed actions, headless Chromium with no sandbox in the non-root container; this is a local development setup, not suitable for exposing to untrusted traffic. No DeepEval, Ragas, Promptfoo, semantic retrieval or new storefront design in this incremental release.
