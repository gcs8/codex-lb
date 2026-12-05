## Why

Background work can outlive its database session or its claim. Request and process cleanup must also finish when readiness fails, startup stops early, or an HTTP consumer disconnects.

## What Changes

- Give refresh and warmup work explicit session ownership and fence recovered automation claims.
- Release readiness, outbound HTTP and startup resources on every exit path.
- Bound archive admission on the event loop and normalize database time filters.
- Correct routing, billing input validation, depletion estimates and dashboard mutation outcomes.

## Impact

Affects backend scheduler, proxy and dashboard services. No new settings or schema migrations.
