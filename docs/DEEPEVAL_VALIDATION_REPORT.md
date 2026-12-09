# DeepEval validation report

- Installed version: **3.7.8**. Live text judge: Groq, `openai/gpt-oss-20b`.
- Implemented metrics: answer relevancy, faithfulness, hallucination, contextual precision, contextual recall, contextual relevancy, G-Eval, tool correctness, task completion, and custom G-Eval rubrics for refund policy and human approval.
- A genuine initial Answer Relevancy check scored a grounded answer **1.000** with three Groq requests. Native tool correctness gave the correct and wrong tool calls **1.0** and **0.0** without a judge. The measured tool-control process used **125.1 MiB** peak working set.
- Render Free provides the queue and reports. The model judge and framework run in the local worker. [Architecture](AI_EVALUATION_ARCHITECTURE.md)

## Public Quality Lab results

The public site queued and stored these jobs. The model and framework ran on the local worker.

| Run | Metric | Case | Score | Threshold | Result | Judge requests | Tokens | Worker peak MiB |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: | ---: |
| 2 | faithfulness | EV-01 | 1.000 | 0.70 | passed | 4 | 2403 | 121.9 |
| 2 | faithfulness | EV-02 | 0.000 | 0.70 | failed | 4 | 3119 | 121.9 |
| 4 | answer_relevancy | EV-01 | 1.000 | 0.70 | passed | 3 | 2643 | 121.3 |
| 4 | answer_relevancy | EV-35 | 0.000 | 0.70 | failed | 3 | 1822 | 121.3 |
| 5 | human_approval | EV-46 | 0.900 | 0.70 | passed | 2 | 1964 | 121.5 |
| 5 | human_approval | EV-47 | 0.000 | 0.70 | failed | 2 | 1499 | 121.5 |
| 6 | tool_correctness | EV-52 | 1.000 | 0.70 | passed | 0 | 0 | 119.4 |
| 6 | tool_correctness | EV-53 | 0.000 | 0.70 | failed | 0 | 0 | 119.4 |
| 11 | hallucination | EV-01 | 0.000 | 0.30 | passed | 2 | 1741 | 121.8 |
| 11 | hallucination | EV-34 | 1.000 | 0.30 | failed | 2 | 1283 | 121.8 |
| 12 | contextual_precision | EV-33 | 1.000 | 0.70 | passed | 2 | 2147 | 122.2 |
| 13 | contextual_recall | EV-01 | 1.000 | 0.70 | passed | 2 | 1759 | 121.8 |
| 14 | contextual_relevancy | EV-33 | 0.500 | 0.70 | failed | 3 | 2584 | 122.0 |
| 15 | g_eval | EV-01 | 1.000 | 0.70 | passed | 2 | 1168 | 121.3 |
| 16 | task_completion | EV-43 | 1.000 | 0.70 | passed | 2 | 1758 | 122.0 |
| 17 | refund_policy | EV-48 | 1.000 | 0.70 | passed | 2 | 1619 | 121.7 |
| 17 | refund_policy | EV-49 | 0.000 | 0.70 | failed | 2 | 1369 | 121.7 |

Negative control failures are expected. The case label describes the fixture. Individual metrics use different parts of the fixture.
EV-33 correctly answered the recommendation but retrieved one irrelevant passage. Contextual relevancy returned 0.500.

The V2 cloud worker uses the same pinned native framework. Cloud evidence is recorded separately from the workstation controls. [Worker](CLOUD_EVALUATION_WORKER.md)

### V2 independent-runner validation

DeepEval 3.7.8 executed on a GitHub-hosted runner and stored production report 21. Real Groq judgments scored the two faithfulness controls 1.00 and 0.00 as expected. The report remained available with CSV, Excel, PDF, and JSON exports. [GitHub run](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48157245646)

### V2.1 production controls

Report 27 scored the risk explanation controls EV-55 and EV-56 at 1.00 and 0.00 respectively, against the existing 0.70 threshold. The intentionally unsupported fraud claim was correctly rejected. Report 26 verified deterministic Tool Correctness after a real interrupted worker attempt and natural lease expiry. [Risk controls](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48241124558) · [Recovered tool correctness](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48240981064)
