# Agent evaluation

The existing DeepEval, Ragas and Promptfoo integrations remain in the Quality Lab. V2 integration tests check payment retries, owned orders and receipts, pending proposals, exact approval, concurrent approvals, remaining amounts, and injected unauthorized tool names. The financial fixture file contains 81 deterministic minor-unit cases. These tests use synthetic records and do not consume AI quota.

Real model and cloud validation are tracked separately in the deployment reports. Contextual relevancy 0.50 reflected irrelevant retrieved material in the EV-33 fixture. Agent goal accuracy 0.00 was a genuine negative judgment on EV-43's synthetic trace. Neither value was a framework crash or proof of a live checkout or refund failure.

## V2 framework evidence

| Report | Metric | Observed scores | Evaluation time | Runner peak memory |
| --- | --- | --- | --- | --- |
| [DeepEval 21](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48157245646) | Faithfulness, DeepEval 3.7.8 | EV-01 1.00, EV-02 0.00 | 57.426 s | 129.1 MiB |
| [Ragas 22](https://github.com/GirishmaSajjarao/Shopora/actions/runs/48157665534) | Answer correctness, Ragas 0.2.15 | EV-01 1.00 | 19.676 s | 527.8 MiB |

Both workers used genuine Groq judgments. Ragas also ran CPU FastEmbed with `BAAI/bge-small-en-v1.5`. The 0.00 score is the expected unsupported-answer control. These times cover evaluation execution and exclude GitHub scheduling and dependency installation. The three additional refund rubrics are implemented and were not part of these hosted jobs.
