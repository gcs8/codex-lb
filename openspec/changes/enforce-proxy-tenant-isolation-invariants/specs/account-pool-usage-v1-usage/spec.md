## ADDED Requirements

### Requirement: Assigned-account aggregate windows

Aggregate usage windows SHALL include only accounts assigned to a scope-enabled key.

#### Scenario: A scoped key has no assigned accounts

- **WHEN** a scoped key has no assigned accounts
- **THEN** its upstream limit list is empty.
