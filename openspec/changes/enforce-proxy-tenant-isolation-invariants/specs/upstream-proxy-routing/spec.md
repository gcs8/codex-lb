## ADDED Requirements

### Requirement: Key-scoped affinity and model policy

The proxy SHALL partition sticky selection, seed and legacy keys by API-key identity. Transcription dispatch SHALL respect the enforced model and source chat SHALL apply enforced reasoning effort to all forwarded selectors. Responses WebSocket turns SHALL use the current key policy for connection selection and reuse.

#### Scenario: A key changes its account assignment during a WebSocket session

- **WHEN** a key changes its account assignment during a WebSocket session
- **THEN** the next turn uses only a currently assigned account.
