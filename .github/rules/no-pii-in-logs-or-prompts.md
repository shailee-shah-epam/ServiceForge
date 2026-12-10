# Rule: no PII or secrets in logs, code, fixtures, or prompts

## Why this exists
ServiceForge handles customer names, contact details, and (eventually) payment data. Once PII reaches a log line, a prompt, or a committed fixture it is very hard to remove.

## The rule
- **Never log** email, phone, payment-card, or customer-identity values. Log ids (`jobId`, `technicianId`, `partId`) only.
- **Never put real PII in** prompts, specs, ADRs, tests, or seed data. Use synthetic values: `jane@example.com`, `+1 555 0100`, `Test Customer`.
- **Never write secrets** (API keys, JWTs, PEM keys, passwords) into files. Use environment variables or placeholders such as `${JIRA_BASE_URL}`.
- If an error message must reference a person or a contact value, reference the record id instead.
- Review agents treat a PII log line or hard-coded secret as a **BLOCKER**, never a nit.

## Enforcement
- Copilot: `.github/hooks/guard.py` denies secrets and PII-in-log-lines in file writes (GR-O1, GR-O2), asks on other real PII (GR-O3), and screens prompts (GR-O5), where the host runs the hook. Secret and credential files are unreadable and unwritable (GR-S2).
- Every host: the review-agent checks this rule on every change; a PII log line or hard-coded secret is a BLOCKER.
