## Why

Native egress and Python egress need consistent handshake, timeout, error and cancellation semantics across direct and routed requests.

## What Changes

Preserve handshake status and fallback provenance, carry the selected transport and timeout budgets into HTTP, and complete owned cleanup on cancellation. Bound helper output, cached clients, WebSocket writes and compact response collection.

## Impact

Affects outbound service clients, per-account circuit breakers and the native egress worker.
