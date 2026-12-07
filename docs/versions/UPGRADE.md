# Shopora v2 — marketplace and quality lab upgrade

This release extends the original FastAPI/SQLite project. It keeps the existing API routes and database tables and adds email verification fields, demo catalogue records, and QA report downloads. The frontend is a redesigned responsive HTML/CSS/JavaScript implementation, not React. Category-level illustrative photographs load from Unsplash and may repeat between products. An offline SVG fallback is included. They are not verified images of the individual fictional products.

## Existing Windows installation (recommended)

1. Save your existing `.env` securely. Stop the existing containers with `docker compose stop` in your existing `shopora` directory. Back up the database: `docker compose cp backend:/data/shopora.db ./shopora_backup.db`. Verify the file is nonempty. Copy the original source directory to a private backup location. Do not run `docker compose down -v`.
2. Extract this ZIP to a **separate** folder, e.g. `Downloads\Shopora_V2`. The extracted source is `Downloads\Shopora_V2\shopora`.
3. From your original `shopora` directory copy the new files over the original source (not `.env`):

```powershell
$src = "$HOME\Downloads\Shopora_V2\shopora"
Copy-Item "$src\backend\*" .\backend -Recurse -Force
Copy-Item "$src\frontend\*" .\frontend -Recurse -Force
Copy-Item "$src\tests\*" .\tests -Recurse -Force
Copy-Item "$src\requirements-dev.txt" . -Force
Copy-Item "$src\UPGRADE.md" . -Force
notepad .env
```

4. Keep existing JWT secret, admin credentials and Gemini key. Keep your working Gemini model. Append the following settings (do not duplicate any existing variables):

```dotenv
EMAIL_VERIFICATION_REQUIRED=true
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_google_app_password_without_spaces
```

Google App Passwords require eligible accounts with two-step verification enabled. Generate at https://myaccount.google.com/apppasswords. Never put the password in JavaScript, Git or chat. Existing accounts are grandfathered as verified. New accounts require a valid code unless email verification is explicitly disabled for local testing. The code expires after 5 minutes, has 5 attempts and a 60-second resend cooldown. SMTP delivery is not tested here. If you do not have SMTP credentials, existing accounts still work; new registrations will fail with a configuration error until SMTP is set up.

5. Run `docker compose up -d --build`, `docker compose ps`, and `Invoke-RestMethod http://localhost:8000/api/health`. Open http://localhost:8080 and refresh (Ctrl+F5). Sign in through the profile icon using your existing account. Admin role routes to management; customer role routes to marketplace. In admin, open QA dashboard, run smoke checks, and export a saved run as PDF, CSV or Excel.

## Fresh installation

Extract and enter `shopora`. Run `Copy-Item .env.example .env`, configure a unique JWT secret and administrator password, configure SMTP as above, and optionally enable Gemini using your existing key and model. Run `docker compose up -d --build`. For a local offline demo only, set `MOCK_MODE=true` and `EMAIL_VERIFICATION_REQUIRED=false`. No real verification is provided when disabled.

## Tests and limitations

Run `py -m venv .venv`, `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`, `.\.venv\Scripts\python.exe -m pytest -v`. The tests use a temporary SQLite database and mock mode, simulate OTP delivery, check registration/verification/login, confirm 308 products across 15 categories, check existing shopping and permission workflows, and validate PDF/CSV/XLSX export signatures and unauthenticated access restrictions. The frontend JS syntax was checked using Node. No browser rendering, real SMTP, Docker build, or live Gemini execution was verified for this release. Existing accounts and historical records are retained by the migration, but take backups before applying it. This is a development release, not a production security audit.

QA runs from the website and exports real saved smoke-check results. DeepEval, Ragas, Promptfoo, Playwright, semantic retrieval, richer product metadata/reviews and full production security features remain pending. Product data is fictional and payments are simulations. The frontend uses plain JS to preserve the existing Docker build pipeline, rather than the previously proposed React/Tailwind migration.
