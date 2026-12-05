## Why

Runtime state and diagnostic artifacts need consistent resource, access and retention limits across the request paths that produce them.

## What Changes

Bound lookup caches and audit writes. Create private files with owner-only access and publish a complete encryption key once. Keep credential processing and diagnostic file writes off the event loop. Apply consistent request metadata, metrics binding and password management contracts.

## Impact

Affects request middleware, dashboard authentication, proxy diagnostics, usage history, traffic capture and dependency updates. Adds no configuration.
