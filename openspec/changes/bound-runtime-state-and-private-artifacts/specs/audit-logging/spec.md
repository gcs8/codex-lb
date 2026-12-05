## ADDED Requirements

### Requirement: Bounded audit submission and private diagnostics

Audit writes SHALL use the background database session and inherit the request ID when one is available. Audit detail fields containing secret, token, password, api_key or authorization SHALL be omitted case-insensitively. Asynchronous submissions SHALL be bounded and report a full queue.

#### Scenario: Bounded audit submission and private diagnostics

- **WHEN** the audit writer is at capacity
- **THEN** existing tasks remain tracked and the additional submission is declined with a warning
