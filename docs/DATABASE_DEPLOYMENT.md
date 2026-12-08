# Database deployment

Render mounts its persistent disk at /data. Shopora opens /data/shopora.db and enables SQLite WAL. The container uses a single process and the service uses a single instance. Keep the database and its WAL sidecars on the same disk.

A fresh service initializes the existing demo catalogue and first administrator from configuration. Local customers, orders, and QA data are separate. Keep the local Docker volume out of the cloud deployment.

Use SQLite's backup API to take a consistent snapshot and run `PRAGMA integrity_check` against the snapshot. Store it privately outside the Git repository. To restore, stop writers, retain the existing disk contents for rollback, and restore an integrity-checked snapshot to the configured database path. Check file ownership before starting Shopora. Verify catalogue IDs and recent order and QA records after the restart. [Existing backup procedure](DEPLOYMENT_GUIDE.md) ? [Render persistent disks](https://render.com/docs/disks)
