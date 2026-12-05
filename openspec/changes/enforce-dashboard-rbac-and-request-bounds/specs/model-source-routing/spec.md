## ADDED Requirements

### Requirement: Buffered source responses are bounded

The proxy MUST limit buffered source responses to 32 MiB for successes and 256 KiB for errors before parsing. An oversized response MUST produce a bounded 502 error.

#### Scenario: Source returns a response above its budget

- **WHEN** a response exceeds its applicable byte limit
- **THEN** the service releases the response and returns an upstream error
