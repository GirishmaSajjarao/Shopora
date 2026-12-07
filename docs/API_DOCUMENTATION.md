# API documentation

OpenAPI is served at `/docs` and `/openapi.json` on port 8000. Protected calls use an Authorization bearer header.

| Route | Access | Behavior |
| --- | --- | --- |
| GET /api/products | Public | Returns current catalogue rows |
| POST /api/chat/customer | Verified user | Returns answer, mode, and retrieved product references |
| POST /api/chat/admin | Administrator | Uses aggregate order and QA data and low-stock records |
| POST /api/admin/qa/jobs/promptfoo-offline | Administrator | Queues six offline assertion regression checks |
| GET /api/admin/qa/jobs/status | Administrator | Returns recent job progress |
| GET /api/admin/qa/{id}/export/{format} | Administrator | Downloads CSV, XLSX, PDF, or JSON |
| GET /api/ready | Public | Confirms the backend can read SQLite |
| POST /api/admin/qa/jobs/{id}/cancel | Administrator | Stops further cases after the current case reaches its next checkpoint |
