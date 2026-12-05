## ADDED Requirements

### Requirement: File finalization identifier

The API and upstream client MUST accept only single path segments composed of ASCII letters, digits, dots, underscores and hyphens. They MUST reject an empty identifier, a single dot or consecutive dots with a 400 validation error before dispatch.

#### Scenario: Invalid identifier

- **WHEN** a finalize call supplies an invalid identifier
- **THEN** validation ends the operation before any upstream request
