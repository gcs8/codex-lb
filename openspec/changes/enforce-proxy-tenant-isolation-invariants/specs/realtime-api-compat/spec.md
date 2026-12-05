## ADDED Requirements

### Requirement: Live connection key policy

Realtime calls and live attachments SHALL require a current API key and enforce its model, account and metering restrictions. The proxy SHALL decline keys with model restrictions or usage limits on opaque SDP and sideband transports before upstream dispatch. Live connections SHALL revalidate the key and account assignment at least every five seconds.

#### Scenario: The key for a live connection becomes inactive

- **WHEN** the key for a live connection becomes inactive
- **THEN** the proxy closes the relay.
