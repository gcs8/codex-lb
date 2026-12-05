## ADDED Requirements

### Requirement: Password work admission

Password setup, change and removal SHALL apply a per-address limit before expensive credential work. Dashboard bcrypt operations SHALL run off the event loop. Invite acceptance SHALL verify the invite before hashing and consume it conditionally.

#### Scenario: Password work admission

- **WHEN** the password management limit is reached
- **THEN** the endpoint returns HTTP 429 with Retry-After
