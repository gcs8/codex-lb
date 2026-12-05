## Why

A client can disconnect while the proxy waits for an upstream WebSocket connection. Trying to send the upstream failure to that client can then raise a second error during request teardown.

## What Changes

Treat a disconnect during delivery of the connect error as a completed notification attempt. Preserve the original upstream failure record and the existing reservation and admission-gate release order.

## Capabilities

### Modified Capabilities

- `responses-api-compat` covers downstream delivery of WebSocket connect failures.

## Impact

This affects the final WebSocket error send in the Responses proxy.
