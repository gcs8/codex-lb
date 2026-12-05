## Why

Fleet monitoring, dashboard projections and proxy requests need consistent authorization and resource bounds across entry points.

## What Changes

- Require resource-specific grants for dashboard fields, filters and actions, and audit operational mutations.
- Require an explicit fleet usage section on monitor keys. Existing fleet monitors need that grant before rollout.
- Bound literal search, HTTP decoding, buffered model-source responses and image work.

## Impact

The fleet, dashboard and proxy API contracts change. There are no new service settings or database migrations.
