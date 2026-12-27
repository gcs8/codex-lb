## MODIFIED Requirements

### Requirement: Idle bridge sessions are swept without request traffic

The system MUST evict idle HTTP-bridge sessions on every replica independently of whether that replica is receiving bridge requests. The sweep MUST reuse the same eligibility the request path applies — a session with pending or queued work, an admission waiter, a handoff in progress, or an unanchored reservation, and a session still inside its idle TTL whose socket has not reached the connection-age limit, MUST NOT be evicted — and MUST close evicted sessions through the existing bounded close path so a slow upstream-reader cancellation cannot block the caller. A sweep failure MUST NOT interrupt the loop that drives it, and MUST NOT prevent the other per-replica bridge upkeep that shares that loop from running.

#### Scenario: A replica with no bridge traffic still evicts idle sessions

- **GIVEN** a replica holds an idle bridge session past its idle TTL and receives no further bridge requests
- **WHEN** the sweep runs
- **THEN** the session is detached from the registry and closed, releasing its upstream WebSocket

#### Scenario: Sweep eligibility matches the request path

- **GIVEN** a session with pending work whose idle TTL has elapsed, and a session used moments ago
- **WHEN** the sweep runs
- **THEN** neither session is evicted

#### Scenario: One failing upkeep pass does not skip the other

- **GIVEN** the durable-ownership reconcile raises on a heartbeat tick
- **WHEN** that tick runs
- **THEN** the idle sweep still runs and the heartbeat loop continues

#### Scenario: Sweeping an empty registry does nothing

- **WHEN** the sweep runs with no registered bridge sessions
- **THEN** no session is closed and no cleanup work is scheduled

## ADDED Requirements

### Requirement: Idle bridge sockets are replaced before the upstream connection limit

An HTTP-bridge session MUST record when its current upstream WebSocket connected, and replacing the connection MUST reset that time. Pruning MUST evict a session whose socket is 50 minutes old or older even when it is inside its idle TTL, and the next request for it MUST open a new socket. Age MUST NOT evict a session that has a pending or queued request, a request whose client left while upstream is still answering, a terminal event still being settled, an admission waiter, a handoff in progress, or an unanchored reservation. A session given to a request that has not registered as a waiter yet MUST NOT be evicted for age for up to 30 seconds, and reuse by another request MUST NOT end that protection. At `max_sessions`, a request MUST wait for already pruned sessions to close, within the existing close timeout, before it is refused for capacity.

#### Scenario: The next request after the age limit uses a new socket

- **GIVEN** an idle bridge session whose socket connected 50 minutes ago and that was used moments ago
- **WHEN** the next request for that session arrives
- **THEN** the old socket is closed and the request completes on a new one
- **AND** the eviction is logged with `reason=websocket_max_connection_age`

#### Scenario: A session with work is kept

- **GIVEN** a bridge session past the age limit with a request in flight, queued, or being settled
- **WHEN** the sweep runs
- **THEN** the session stays registered and its socket stays open

#### Scenario: A reconnect resets the age

- **GIVEN** a bridge session past the age limit
- **WHEN** its connection is replaced
- **THEN** the next sweep does not evict it for age

#### Scenario: A full registry waits for the aged socket

- **GIVEN** a registry at `max_sessions` whose only session was just pruned for age and is still closing
- **WHEN** a request for another session arrives
- **THEN** it waits for the close and then opens its socket

### Requirement: Bridge reader failure does not wait for itself

When a failing upstream reader runs its session's retirement in a child task, it MUST first give up the session's reader slot so that closing the session does not cancel and wait for that same reader. The retirement task MUST stay tracked so that shutdown waits for it.

#### Scenario: Reader failure closes the session at once

- **GIVEN** a bridge session whose upstream socket fails
- **WHEN** its reader retires the session
- **THEN** the session closes without the one-second reader cancellation timeout

#### Scenario: Shutdown waits for a running retirement

- **GIVEN** a failing reader whose retirement is still running
- **WHEN** all bridge sessions are closed for shutdown
- **THEN** shutdown finishes only after that retirement
