## ADDED Requirements

### Requirement: Authentication telemetry uses route defaults

Image authentication error telemetry SHALL use route defaults without reading the rejected request body.

#### Scenario: Authentication telemetry uses route defaults

- **WHEN** authentication fails on an image route
- **THEN** the handler records the rejection without requesting additional bytes
