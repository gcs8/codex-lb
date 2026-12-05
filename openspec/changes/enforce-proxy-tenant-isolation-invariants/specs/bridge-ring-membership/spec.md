## ADDED Requirements

### Requirement: Scoped continuity recovery

The proxy SHALL require matching API-key scope on durable operation and transcript reads, including every parent turn. Bridge session recovery SHALL retain file and hard turn-state ownership and apply quarantine, account scope and owner forwarding before session reuse. Internal forwards SHALL authenticate the authorization context, issuance time and reservation owner.

#### Scenario: A replica recovers a request with an input file

- **WHEN** a replica recovers a request with an input file
- **THEN** it selects only the file owner in the current key scope.
