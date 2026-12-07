# V10 deployment checkpoint

The backend uses the existing Python 3.12 container and named SQLite volume. Gemini pacing adds an optional daily request budget in UTC and jitter on temporary failures. Usage and the budget remain process-local. Full production deployment and multi-worker coordination remain open.
