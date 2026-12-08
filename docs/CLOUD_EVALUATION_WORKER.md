# Independent cloud evaluation worker

GitHub Actions executes one evaluation batch from the Neon queue on a standard Linux runner. The scheduled workflow runs at minute 23 each hour and skips framework installation when the queue is empty. GitHub scheduling can be delayed. A scoped workflow-dispatch token is optional for prompt submission-triggered execution. The workflow also accepts a validated job ID for authorized verification.

```mermaid
flowchart LR
  Admin --> QualityLab
  QualityLab --> Neon
  Scheduler --> Runner[GitHub Actions]
  Runner --> Neon
  Runner --> Groq
  Runner --> FastEmbed
  Neon --> Reports
```

A bounded claim lease tracks retries and excludes stale results. Reports distinguish GitHub Actions execution from workstation execution and record the GitHub run ID. This workflow performs repository evaluation batches. It is not an always-on application worker. [GitHub-hosted runner billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
