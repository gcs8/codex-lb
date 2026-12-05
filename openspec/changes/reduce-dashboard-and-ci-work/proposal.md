## Why

Every dashboard route loads all translations and polls the complete seven-day overview to display a single timestamp. CI repeatedly builds the same assets and recreates a seeded schema between database tests.

## What Changes

- Load optional translations on demand and request only the usage synchronization timestamp for the footer.
- Reuse frontend build output and seeded test database state, preserve required checks and weight integration shards by estimated work.

## Impact

The dashboard adds a read-only timestamp endpoint under the same access controls as overview. Existing overview responses, report output and test selection stay compatible.
