## ADDED Requirements

### Requirement: Additional quota evidence expires within its window

Routing SHALL require additional quota evidence to satisfy both polling freshness and the lifetime of its reported window (seven days if unknown). A stale window MUST NOT grant quota-gated admission or a routing policy override.

#### Scenario: A short window expires before the polling freshness cutoff
- **WHEN** a gated account's only quota sample predates its one-minute window but satisfies polling freshness
- **THEN** the sample cannot admit the account or grant burn-first priority
