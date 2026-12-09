# Security validation

Regression coverage uses synthetic identities and disposable databases. Account and chat tests check role and owner boundaries, historic-context suppression and deliberate multi-turn continuity, OTP and credential revocation, malformed photos, private invoices, consent-based history, coupon replay, moderation and notification ownership. Separate browser coverage tests reopening, clear and new conversation actions and account switching after a delayed response.

Ordinary chat messages remain ephemeral. Session tokens, password-reset codes, private profile images and evidence are excluded from normal logs and analytics responses. The legacy data and V2.1 rollback tag are retained.
