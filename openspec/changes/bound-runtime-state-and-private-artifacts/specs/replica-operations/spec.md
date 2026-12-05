## ADDED Requirements

### Requirement: Metrics listener address

The standalone metrics listener SHALL bind to the application host selected by the CLI or its HOST environment default.

#### Scenario: Metrics listener address

- **WHEN** the application starts with a selected host and metrics enabled
- **THEN** both listeners bind to the selected host
