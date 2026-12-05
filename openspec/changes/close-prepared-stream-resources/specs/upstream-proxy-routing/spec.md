## ADDED Requirements

### Requirement: Private SOCKS sessions retain cleanup ownership

The HTTP and WebSocket SOCKS transports MUST retain ownership of each private session until a streaming response or connection context takes ownership. Before that transfer, cleanup MUST close the session exactly once and finish despite cancellation.

#### Scenario: Cleanup before handoff

- **WHEN** a routed transport exits before ownership transfers
- **THEN** the session closes before the original cancellation propagates
