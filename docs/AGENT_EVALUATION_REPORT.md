# Agent evaluation

The existing DeepEval, Ragas and Promptfoo integrations remain in the Quality Lab. V2 integration tests check payment retries, owned orders and receipts, pending proposals, exact approval, concurrent approvals, remaining amounts, and injected unauthorized tool names. The financial fixture file contains 81 deterministic minor-unit cases. These tests use synthetic records and do not consume AI quota.

Real model and cloud validation are tracked separately in the deployment reports. Contextual relevancy 0.50 reflected irrelevant retrieved material in the EV-33 fixture. Agent goal accuracy 0.00 was a genuine negative judgment on EV-43's synthetic trace. Neither value was a framework crash or proof of a live checkout or refund failure.
