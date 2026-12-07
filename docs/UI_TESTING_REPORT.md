# Shopora UI testing report

## Coverage

Chromium used the deployed Nginx pages and image files. Its API traffic went to the existing FastAPI application using disposable SQLite data. OTP delivery was captured locally so the real validation and registration routes could run without sending email. Chat used the existing mock-mode API. No real cart, account, stock or order data was used for those browser checks.

Coverage included homepage and department navigation, native image loading, keyboard search suggestions, filtering, price sorting, product details and zoom, comparison, light/dark persistence, registration, OTP, wishlist, cart, simulated payment, order history, both assistant interfaces, customer/admin authorization, administration, Quality Lab controls, case filtering and JSON export.

- The final redesign browser script passed and captured all eight screenshots. The legacy Playwright suite passed 12/12 on the local deployment, recorded in QA run 19.
- The final desktop Chromium run measured 520 ms first contentful paint and 467,834 encoded asset bytes. The screenshot review confirmed the local font, responsive storefront, product gallery with INR price and the reorganized Quality Lab.
- Existing backend test result: 22 offline checks and 8 workspace tests passed. The 22 include actual Promptfoo CLI scenarios. Pytest emitted the existing Starlette/AnyIO deprecation warning.
- Responsive checks covered 360, 390, 430, 768, 1024, 1280, 1440 and 1920 CSS pixels.
- Browser checks capture uncaught errors, unexpected console errors and failed static assets. Admin-only feature checks use authorized, disposable test identities.
- Live SMTP, fresh live model evaluations, screen reader sessions, cross-engine testing and Lighthouse scoring were outside this UI verification.

## Reproduce

```powershell
docker compose build frontend
docker compose up -d --no-deps --wait frontend
Get-Content -Raw scripts/test_storefront.py | docker compose exec -T backend python -
docker compose cp backend:/tmp/shopora-ui-screenshots/. artifacts/ui
```

The image auditor takes a live public catalogue URL or saved raw JSON, checks format and size, and writes the coverage breakdown to [IMAGE_AUDIT_REPORT.md](IMAGE_AUDIT_REPORT.md).

## Screenshots

- [Desktop storefront](../artifacts/ui/storefront-desktop.png)
- [Mobile storefront](../artifacts/ui/storefront-mobile.png)
- [Product detail](../artifacts/ui/product-desktop.png)
- [Customer assistant](../artifacts/ui/assistant-desktop.png)
- [Administrator overview](../artifacts/ui/admin-desktop.png)
- [Quality Lab desktop](../artifacts/ui/quality-lab-desktop.png)
- [Quality Lab mobile](../artifacts/ui/quality-lab-mobile.png)

The navigation regression checks reload a filtered catalogue, open a direct product link, navigate back and forward, and check recently viewed items. They also download JSON, PDF, Excel, and CSV reports through Quality Lab.
