"""The internal, HMAC-authenticated job-submission API.

Never a public unauthenticated "generate report" endpoint (see
api/main.py's module docstring): every mutating route requires a valid
HMAC signature, and even a valid request only enqueues a job -- it never
generates a report inline in the request/response cycle."""
