# Deployment guide

Use Docker Desktop with the Compose file in this directory. Both published ports bind to loopback. Back up SQLite with its backup API before migrations. Keep the named volume during upgrades and verify the health endpoint and catalogue after recreating containers.

```powershell
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
```

The backend image runs as a non-root user. The deployment uses one application process for QA workers and Gemini pacing. A shared scheduler is required before scaling beyond one worker.


## SQLite backup and recovery

SQLite's backup API creates a consistent snapshot even while the backend is running. Choose a unique destination and store it securely.

```powershell
$snapshot = "shopora-$(Get-Date -Format 'yyyyMMdd-HHmmss').db"
docker compose exec -T backend python -c "import sqlite3,sys; src=sqlite3.connect('file:/data/shopora.db?mode=ro',uri=True); dst=sqlite3.connect(sys.argv[1]); src.backup(dst); print(dst.execute('PRAGMA integrity_check').fetchone()[0]); dst.close(); src.close()" "/tmp/$snapshot"
docker compose cp "backend:/tmp/$snapshot" "./$snapshot"
```

Validate a restore in a fresh volume first. Keep the original volume available for rollback. Use a stopped backend for a planned production database replacement.
