# Shopora V6 – Framework integration preview

This upgrade preserves V5 SQLite storage, SMTP settings, rate limiting, and existing QA history. It adds actual framework adapters, not synthetic metrics. Framework packages could not be downloaded or executed in the build environment. Docker dependency resolution and live metric execution must be verified locally. No additional API key is required. Gemini judges consume the existing project's quota.

## Windows PowerShell installation

Extract into `Downloads\Shopora_V6_Evaluation_Upgrade`. In the existing `Downloads\Shopora_Project\shopora` folder:

```powershell
docker compose stop
docker compose cp backend:/data/shopora.db ./shopora_v5_backup.db
Get-Item .\shopora_v5_backup.db
Copy-Item -Path "." -Destination "$HOME\Downloads\Shopora_V5_Backup_$(Get-Date -Format yyyyMMdd_HHmmss)" -Recurse
$src = (Get-ChildItem "$HOME\Downloads\Shopora_V6_Evaluation_Upgrade" -Filter evaluation_v6.py -Recurse -File | Where-Object {$_.Directory.Name -eq 'backend'} | Select-Object -First 1).Directory.Parent.FullName
Test-Path "$src\backend\evaluation_v6.py"
```
Only if True, copy backend, frontend, tests and docs (leave .env and docker-compose.yml unchanged):

```powershell
Copy-Item "$src\backend\*" .\backend -Recurse -Force
Copy-Item "$src\frontend\*" .\frontend -Recurse -Force
Copy-Item "$src\tests\*" .\tests -Recurse -Force
Copy-Item "$src\V6_UPGRADE.md" . -Force
docker compose up -d --build
docker compose ps
docker compose exec backend python -c "from importlib.metadata import version; print('DeepEval:',version('deepeval')); print('Ragas:',version('ragas'))"
docker compose exec backend promptfoo --version
```

Open localhost:8080, Ctrl+F5, login as administrator, Quality Lab. Run one suite at a time: Promptfoo (4 actual chatbot calls), DeepEval (2 cases with answer relevancy/faithfulness), Ragas (2 faithfulness cases). Judge calls are limited to eight logical calls per case, plus target generation; provider-level retries can increase attempts. Each call shares the V5 process-wide rate limiter. No mock score is reported when execution fails. A judge can still be wrong; score is not a guarantee of factual correctness. Framework runs use the original chatbot service and supplied context (not semantic retrieval). Do not use real sensitive customer data in the demo. Promptfoo evaluates captured live outputs with CLI deterministic assertions, not full red-team coverage. Native V3/V5 assertions remain separate. The framework sample suite is intentionally small to conserve free quota; full metrics/dataset expansion remain pending.

If Docker build fails, send the final build error, do not delete volumes. The previous V5 images can be started with `docker compose up -d --no-build` if the old images are still present. To restore source, copy from the V5 backup. Framework imports/CLI and live generation are not verified here. Do not run multiple suites repeatedly on free tier.

## References
- https://deepeval.com/guides/guides-using-custom-llms
- https://docs.ragas.io/en/v0.2.15/howtos/integrations/langchain/
- https://www.promptfoo.dev/docs/configuration/expected-outputs/#running-assertions-directly-on-outputs

## Local regression tests
`python -m pytest -q tests` with base requirements installed. The framework wiring regression deliberately uses a stub evaluator; this is not a real LLM metric run. The real framework dependencies are listed separately in backend/requirements-eval.txt and installed by Docker. No actual judge scores are bundled.
