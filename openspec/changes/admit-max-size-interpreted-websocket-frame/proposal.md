## Why

A decoded 16 MiB interpreted frame fills the 32 MiB queue budget with its original text and parsed payload. Event metadata can then prevent delivery to a consumer whose queue is empty.

## What Changes

Allow metadata overhead for one interpreted frame when its two text representations fit the empty queue. Charge its full size while buffered.

## Capabilities

### Modified Capabilities

- `responses-api-compat` specifies admission to the decoded native WebSocket receive queue.

## Impact

The Python adapter handles the single-frame boundary. The bundled helper interprets frames up to 1 MiB and relays larger frames as opaque text.
