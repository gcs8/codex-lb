## ADDED Requirements

### Requirement: WebSocket connect failure survives downstream disconnect

The Responses proxy MUST release the request reservation, record the upstream connect failure when request logging is enabled, and release any held response-create gate before sending the client its error event. If the client has disconnected or the socket has closed, the failure notification MUST finish without propagating the disconnect or retrying the send.

#### Scenario: Client leaves during an upstream connect attempt

- **WHEN** an upstream WebSocket connect fails and the downstream socket closes before the proxy can send the error event
- **THEN** the request log retains the upstream failure and the request's reservation and response-create gate have been released
- **AND** the downstream send failure does not escape the notification handler
