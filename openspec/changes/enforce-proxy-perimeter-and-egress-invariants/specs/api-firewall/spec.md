## MODIFIED Requirements

### Requirement: Firewall enforcement for protected proxy paths
The application MUST enforce firewall allowlist for mount-relative HTTP paths at or below `/v1`, `/backend-api/codex`, `/backend-api/transcribe`, `/backend-api/files`, `/backend-api/wham/agent-identities/jwks`, `/api/codex/usage` and `/api/codex/rate-limit-reset-credits`.

#### Scenario: Allowlist disabled when empty
- **WHEN** allowlist is empty
- **THEN** protected proxy requests are allowed

#### Scenario: Allowlist active blocks unlisted client
- **WHEN** allowlist contains one or more IP entries and request client IP is not listed
- **THEN** protected proxy request returns HTTP 403 with OpenAI-style error code `ip_forbidden`

#### Scenario: Dashboard endpoints are not restricted
- **WHEN** allowlist is active
- **THEN** dashboard management endpoints remain accessible (subject to dashboard auth only)
