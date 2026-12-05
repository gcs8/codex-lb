## ADDED Requirements

### Requirement: Bounded worker caches

The firewall, user ID, username, external identity, account selection and SQLite bulk history caches SHALL each have a finite entry limit. A cache fill SHALL evict the oldest entry at capacity. Dashboard user reads completed across invalidation SHALL NOT repopulate the invalidated cache.

#### Scenario: Bounded worker caches

- **WHEN** a cache receives a new key at capacity
- **THEN** the new value is available and the oldest entry is released
