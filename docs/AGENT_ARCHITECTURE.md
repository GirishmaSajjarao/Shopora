# Refund assistant architecture

The lightweight persistent state machine uses the provider's native tool calls. Groq uses the configured GPT-OSS model. Gemini has a function-call adapter for local use. The existing shared provider pacing applies, and each turn has four model steps and a wall-clock deadline. The customer separately permits proposal submission. The model has owner-scoped lookups and proposal tools. Approval and financial execution are server-side administrator operations.

Bounded history belongs to an authenticated user, indexed by user and update time. Tool telemetry stores the allowlisted tool name, outcome and latency. The service strips configured secrets, email addresses and card-like digit sequences before storing or forwarding chat messages.
