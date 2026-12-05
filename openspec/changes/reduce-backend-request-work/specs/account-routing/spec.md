## ADDED Requirements

### Requirement: Relative availability diagnostic level

Relative availability routing SHALL format and emit candidate, top-K and winner diagnostics only when DEBUG logging is enabled. The log level SHALL preserve the selection weights and chosen account for a given draw.

#### Scenario: Production logging

- **WHEN** the selector evaluates candidates with the logger set to INFO
- **THEN** it selects the account without formatting or emitting the diagnostic scoreboard
