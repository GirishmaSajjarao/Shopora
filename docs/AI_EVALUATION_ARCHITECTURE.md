# AI evaluation architecture

The [Shopora Quality Lab](https://shopora-0xlw.onrender.com/) queues DeepEval and Ragas jobs from the administrator screen. The web process uses the Render Free lite image. It does not import either evaluation framework. A workstation worker claims one persisted Neon job, runs one framework subprocess, and writes the result to the existing Quality Lab history. Reports identify this as local worker execution using a live model judge. If the workstation is stopped, queued jobs wait.

The worker reads a TLS database connection and the chosen model provider credentials through its environment. The production service and worker must agree on the provider and model. With development and framework dependencies installed, start the worker with `python backend/evaluation_worker.py`. The `--once` option handles at most one job. The worker uses `DATABASE_URL`, `SHOPORA_AI_PROVIDER`, `GROQ_API_KEY`, and `GROQ_MODEL` for the current hosted configuration. Keep values in a protected process environment.

An administrator selects a framework, metric, dataset and one to three cases. The [versioned dataset](../backend/evaluation_cases.json) has 54 synthetic cases across catalogue, safety, and returns. Tool calls in these fixtures are evaluation inputs. The worker cannot execute those tools. One queue slot, one subprocess, a 270-second worker timeout, a maximum of eight provider attempts reserved per judged case, and a persistent daily reservation limit protect free-tier quota. Worker crashes and expirations mark jobs failed. Scores are omitted for unsupported or failed executions. Hallucination rates are interpreted with a lower-is-better threshold.

DeepEval 3.7.8 uses native metrics through a custom LLM adapter, with schema validation on judge output. The refund-policy and human-approval metrics use custom criteria in DeepEval G-Eval. Ragas 0.2.15 uses native metrics through its LangChain wrapper. The response relevancy, answer correctness, and semantic similarity metrics require embeddings. Install `backend/requirements-embeddings.txt` on the worker and set `SHOPORA_EMBEDDING_MODEL=BAAI/bge-small-en-v1.5`. FastEmbed computes embeddings locally on CPU. With embeddings absent those metrics report unsupported without a score. Groq supplies text generation. [DeepEval metrics](https://deepeval.com/docs/metrics-introduction) · [Ragas metrics](https://docs.ragas.io/en/v0.2.15/concepts/metrics/available_metrics/) · [FastEmbed models](https://qdrant.github.io/fastembed/examples/Supported_Models/)

JSON, PDF, Excel, and CSV use the existing Quality Lab exports. Framework version, dataset, metric and definition, configured model, thresholds, and actual outcomes are retained with the report. JSON and tabular formats also retain case token usage and worker memory. Workstation peak working set is measured separately from Render process memory.

## Returns and simulated refunds

Customers can request a return for their own delivered orders. The agent checks ownership, delivery status, and prior requests. An administrator reviews the request. Approval records one full simulated refund and updates the order in the same transaction. Repeated approvals return the original resolution. Declined requests retain the decision. This workflow uses the existing simulated checkout and sends no real payment or refund.

The V2 repository also provides a GitHub Actions execution profile with a scoped Neon role. See [the cloud worker](CLOUD_EVALUATION_WORKER.md).

## Report Center data flow

~~~mermaid
flowchart LR
    Queue[Existing worker queue] --> QA[(Original QA evidence)]
    Direct[Direct evaluations] --> QA
    QA --> Index[(Report summary index)]
    Admin[Administrator Quality Lab] --> API[Report Center API]
    API --> Index
    API --> QA
    API --> Preferences[(Administrator annotations)]
~~~

The existing worker publishes to the QA evidence table. The application indexes missing worker reports on startup and during list retrieval. Direct runs update their index alongside the current snapshot. Search, filtering, counts and sorting use the compact index. Details, comparisons and exports read raw evidence only for selected report IDs and apply credential redaction to the served copy.

| Route | Purpose |
| --- | --- |
| GET /api/admin/report-center | Paginated summary, search, counts and analytics |
| GET /api/admin/report-center/{id} | Selected report evidence and execution metadata |
| PUT /api/admin/report-center/{id} | Save administrator annotations |
| POST /api/admin/report-center/compare | Compare two to four reports |
| POST /api/admin/report-center/bulk | Create a bounded ZIP of selected exports |

Every route uses the existing administrator dependency. Query values are bound parameters. Raw database evidence and original report IDs remain available to existing integrations.

## Premium management integration

Execution counts come from direct and hosted job records. Report rows display recorded job execution status independently from evaluation outcome. Queued hosted jobs with a previous attempt contribute to pending retries. The original queue, evidence and worker lease contract remain in place. [Live validation](PREMIUM_MANAGEMENT_VALIDATION.md)
