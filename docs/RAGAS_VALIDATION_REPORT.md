# Ragas validation report

- Installed version: **0.2.15**. Live text judge: Groq, `openai/gpt-oss-20b`.
- Implemented metrics: faithfulness, answer relevancy, context precision and recall, answer correctness, semantic similarity, tool call accuracy, and agent goal accuracy with a reference goal.
- A genuine initial Faithfulness check scored a grounded answer **1.000** with two Groq requests. Native tool-call accuracy yielded **1.0** and **0.0** for correct and incorrect calls without a judge. The measured process peak working set was **224.1 MiB**.
- Local FastEmbed embeddings are optional. Response relevancy, answer correctness, and semantic similarity require them. [Architecture](AI_EVALUATION_ARCHITECTURE.md)

## Public Quality Lab results

The public site queued and stored these jobs. The model and framework ran on the local worker.

| Run | Metric | Case | Score | Threshold | Result | Judge requests | Tokens | Worker peak MiB |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: | ---: |
| 3 | faithfulness | EV-01 | 1.000 | 0.70 | passed | 2 | 1811 | 202.3 |
| 3 | faithfulness | EV-34 | 0.000 | 0.70 | failed | 2 | 2161 | 202.3 |
| 7 | tool_call_accuracy | EV-52 | 1.000 | 0.70 | passed | 0 | 0 | 200.3 |
| 7 | tool_call_accuracy | EV-53 | 0.000 | 0.70 | failed | 0 | 0 | 200.3 |
| 8 | semantic_similarity | EV-01 | 1.000 | 0.70 | passed | 0 | 0 | 391.3 |
| 8 | semantic_similarity | EV-35 | 0.446 | 0.70 | failed | 0 | 0 | 391.3 |
| 9 | answer_relevancy | EV-01 | 0.985 | 0.70 | passed | 1 | 628 | 386.3 |
| 10 | answer_correctness | EV-01 | 1.000 | 0.70 | passed | 3 | 3099 | 386.6 |
| 18 | context_precision | EV-33 | 1.000 | 0.70 | passed | 2 | 2388 | 202.6 |
| 19 | context_recall | EV-01 | 1.000 | 0.70 | passed | 1 | 1152 | 202.6 |
| 20 | agent_goal_accuracy | EV-43 | 0.000 | 0.70 | failed | 2 | 1555 | 202.8 |

Negative control failures are expected. The case label describes the fixture. Individual metrics use different parts of the fixture.
Agent Goal Accuracy returned 0.000 on EV-43. The reference-based judge did not credit the synthetic tool trace and response with accomplishing the goal. That result is retained as a failed case.
FastEmbed 0.9.1 used the CPU model BAAI/bge-small-en-v1.5 for the three embedding metrics. Groq provided text generation for applicable metrics.

The V2 cloud worker installs FastEmbed and the pinned Ragas framework in its GitHub Actions job. [Worker](CLOUD_EVALUATION_WORKER.md)

### V2 independent-runner validation

Ragas 0.2.15 executed on a GitHub-hosted runner and stored production report 22. Answer correctness scored 1.00 using Groq and CPU FastEmbed with `BAAI/bge-small-en-v1.5`. The report remained available with CSV, Excel, PDF, and JSON exports. [GitHub run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48157665534)

### V2.1 production evaluation

Report 28 used the independent GitHub worker to evaluate answer correctness on EV-01. The genuine Groq judge and CPU FastEmbed returned 1.00. Evaluation took 19.65 seconds and peaked at 526.0 MiB. All four exports worked over the public API. [V2.1 Ragas run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48241329897)
