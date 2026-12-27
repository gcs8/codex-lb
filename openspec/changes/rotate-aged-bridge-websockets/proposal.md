# Change: rotate-aged-bridge-websockets

## Why

OpenAI closes every Responses WebSocket after 60 minutes (`websocket_connection_limit_reached`), even while it is answering. The HTTP bridge did not track how old its sockets are, so a conversation that kept a socket busy ran into the limit mid-request. The fork's production log shows 59 such failures in about three weeks.

Separately, when a bridge reader fails it starts the session's retirement in a child task and waits for it. That child cancelled the reader and waited one second for it to stop, which it could not do because it was waiting for the child.

Port of Soju06/codex-lb#2830.

## What Changes

- A bridge session records when its current socket connected. Replacing the connection resets that time.
- Pruning also retires an idle session whose socket is 50 minutes old, even when it was used recently. The next request opens a new socket.
- A session with work is never retired for age. Work includes a request whose client left while upstream still answers, a final reply that is still being settled, and a request that was handed the session less than 30 seconds ago and just before the limit.
- When the session registry is full, a new request waits for an already pruned session to close instead of being refused with 429.
- A failing reader gives up its slot on the session before retirement starts, so nothing waits for it. Shutdown still waits for that retirement.

No new setting and no schema change.

## Differences from upstream

- The guards for a request whose client left and for a request handed over just before the limit are fork additions.
- `replace_connection` requires the new connect time, so no caller can keep the old one.
- Upstream also moved the reconnect finalizer to another file to stay inside a line budget. The fork has room and leaves it in place.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `sticky-session-operations`: MODIFIED "Idle bridge sessions are swept without request traffic"; ADDED "Idle bridge sockets are replaced before the upstream connection limit" and "Bridge reader failure does not wait for itself".

## Impact

- Code: `http_bridge/helpers.py`, `http_bridge/mixin.py`, `http_bridge/upstream_events.py`, `_service/support.py`.
- Operators: `evict_idle` events carry `reason=websocket_max_connection_age` for these retirements. No action needed.
- Limit: a session that is never idle between minute 50 and minute 60 can still reach the upstream limit.
