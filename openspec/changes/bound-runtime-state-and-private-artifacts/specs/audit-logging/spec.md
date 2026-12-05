## ADDED Requirements

### Requirement: Bounded audit submission and private diagnostics

Audit writes SHALL use the background database session and inherit the request ID when one is available. Audit detail fields naming credentials, including compound secret, token, password, authorization, API key and private key fields in snake_case or camelCase, SHALL be omitted. Non-secret identifier and prefix fields ending in _id or _prefix, or their camelCase equivalents, SHALL be retained. Asynchronous submissions SHALL be bounded and report a full queue.

#### Scenario: Bounded audit submission and private diagnostics

- **WHEN** the audit writer is at capacity
- **THEN** existing tasks remain tracked and the additional submission is declined with a warning
