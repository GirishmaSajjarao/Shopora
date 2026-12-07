# Testing guide

Run the CLI and retrieval tests in the backend image with networking disabled.

```powershell
docker compose build backend
docker run --rm --network none shopora-backend python -m pytest -q -p no:cacheprovider -o asyncio_default_fixture_loop_scope=function /app/offline_tests/test_promptfoo.py /app/offline_tests/test_retrieval.py /app/offline_tests/regression_suite.py
```

The existing `regression_suite.py` uses disposable SQLite and can be passed explicitly to pytest. In Quality Lab, the offline Promptfoo suite covers valid and invalid outputs and records the actual CLI grade for each fixture. Its test status compares that grade to the expected grade. Use the separate live framework suites to evaluate Gemini responses.
