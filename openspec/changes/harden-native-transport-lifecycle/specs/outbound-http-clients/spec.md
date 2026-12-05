## ADDED Requirements

### Requirement: Native transport attempts preserve failure provenance and ownership

Direct native WebSocket handshakes SHALL preserve upstream HTTP status and identify upgrade service failures, explicit edge challenges and connect timeouts for HTTP fallback. TLS verification failures SHALL preclude same-contract retry. Helper lifecycle failures SHALL be account-neutral. HTTP fallback SHALL use the selected native client and remaining request budget. Routed streaming SHALL carry connect and response-head budgets. Cancellation SHALL complete owned transport cleanup and release half-open probes.

#### Scenario: HTTP follows an upgrade rejection

- **WHEN** the streaming transport selects HTTP after an eligible upgrade rejection
- **THEN** the HTTP attempt uses its rebuilt HTTP body, the selected route or direct native client, and the remaining time budgets

### Requirement: Native helper resources have bounded lifetimes and sizes

The helper SHALL bound serialized WebSocket event lines, handshake error bodies, write duration, retained HTTP clients and compact collection bytes. A cancelled socket SHALL cease emitting before cancellation acknowledgement. Helper shutdown SHALL join active tasks and flush accepted output on input failure. TLS WebSocket connections SHALL reuse the system trust configuration.

#### Scenario: Compact collection reaches its byte budget

- **WHEN** the accumulated compact response exceeds its byte budget
- **THEN** that request receives an invalid compact response result

#### Scenario: Native helper cancels a socket

- **WHEN** the helper acknowledges cancellation of an active socket
- **THEN** the socket has stopped producing events and sibling requests remain available

## MODIFIED Requirements

### Requirement: Native SSE framing is an explicitly negotiated transport mode

The native protocol MUST advertise and the Python adapter MUST require
`http_sse_v1` before dispatch. HTTP requests MAY include SSE framing options
with positive idle timeout and event byte limit. Without these options, and
for HTTP statuses at least 400, the worker MUST preserve raw chunk output.
With these options and a successful HTTP response selected for framing, Rust
MUST emit complete SSE text blocks and own byte framing and the deadline between active body reads. Bytes of an in-progress SSE event or comment MUST reset the deadline. Whitespace-only separators between events MUST preserve the current deadline.
Python MUST NOT reframe these blocks or replay a dispatched request.
IPC text fragments MUST be bounded to at most 16 KiB of UTF-8, with an explicit
continuation flag; the adapter MUST join them before exposing an event and
MUST reject a clean EOF that leaves an incomplete event.

#### Scenario: Old helper cannot silently ignore framing options

- **WHEN** an installed helper omits `http_sse_v1`
- **THEN** negotiation fails before HTTP dispatch
- **AND** the adapter does not fall back to another transport

#### Scenario: Partial bytes keep the upstream stream active

- **WHEN** partial event bytes arrive within each configured idle interval without completing an SSE block
- **THEN** the Rust body-read deadline resets on activity
- **AND** no premature event-wait timeout is introduced in Python

#### Scenario: HTTP error and ordinary body consumption

- **WHEN** SSE options are absent or the HTTP response status is at least 400
- **THEN** consumers receive the ordinary raw body chunk contract

#### Scenario: One framed request fails or is cancelled

- **WHEN** one framed stream exceeds its byte limit, times out, or is cancelled
- **THEN** only that attempt terminates and its stream registration is released
- **AND** unrelated requests sharing the helper remain usable
- **AND** failure diagnostics do not contain upstream body content or credentials
