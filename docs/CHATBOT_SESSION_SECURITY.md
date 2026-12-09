# Chatbot session security

V2.1 fetched the complete regular assistant history at panel opening and automatically fed the latest five saved turns back into prompts. Account/role filters were already present in the database query, but the frontend shared its mutable panel and request state. A delayed response could write into the shared panel after an account switch, and close merely hid old DOM. The old code established a race and an unwanted automatic history path. Historical cross-account exposure outside that risk was not confirmed.

V2.2 recreates the panel and context on open, close, clear, logout and account change. Abort controllers and identity checks fence delayed work. A server session is bound to its authenticated customer or administrator, JWT session and assistant kind, expires after 30 minutes and holds five turns. New turns are ephemeral. Legacy history rows are retained and excluded from regular chat. The refund agent uses a distinct persistent workflow protocol.
