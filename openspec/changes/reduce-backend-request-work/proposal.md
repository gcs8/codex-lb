## Why

Request admission, compact input fitting and dashboard history reads repeat work on the critical path.

## What Changes

Reuse request-local measurements and serialized data, batch equivalent history lookups, and index account-scoped reads. Preserve selection, accounting, ordering and historical archive visibility.

## Impact

Affects backend request processing, dashboard repositories and the database index catalog.
