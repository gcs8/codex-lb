## ADDED Requirements

### Requirement: Proxy failure settlement and resource ownership

The proxy SHALL confirm settlement or release of a request's API-key reservation before applying account error health. A retry SHALL have at most one open reservation. Termination SHALL release owned stream, admission and account resources. Bridge handoff failure SHALL release waiters. Durable bridge cleanup SHALL preserve aliases and leases of a concurrent live owner. Probe admission SHALL remain valid across ordinary lease releases when account health and the reserved selection timestamp are unchanged.

#### Scenario: A keyed request fails over

- **WHEN** an upstream account fails and another account finishes the request
- **THEN** the request settles once before the failed account receives its health update

#### Scenario: Bridge ownership changes during cleanup

- **WHEN** maintenance observes an inactive session and another replica renews it before deletion
- **THEN** the renewed session retains its aliases

#### Scenario: A durable takeover races another claimant

- **WHEN** two claimants request takeover of the same live owner epoch
- **THEN** only one claimant advances the epoch, and a stale claimant cannot register session headers for the new owner

#### Scenario: A response contains a partially repeated parallel tool call

- **WHEN** the WebSocket relay removes previously forwarded calls from a parallel tool call
- **THEN** the downstream frame contains only the remaining calls

#### Scenario: A forwarded compact request exhausts its budget

- **WHEN** the receiver rejects routing before selecting an account
- **THEN** the origin retains the reservation
- **WHEN** the receiver selects an account and its compact preflight budget expires
- **THEN** the receiver releases the reservation and acknowledges cleanup with HTTP 200 and a terminal timeout event
