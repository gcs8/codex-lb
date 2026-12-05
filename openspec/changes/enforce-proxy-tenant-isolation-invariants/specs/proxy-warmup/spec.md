## ADDED Requirements

### Requirement: Authenticated warmup admission

Warmup SHALL require an active proxy API key and check applicable model, admission and usage limits for each submission. The client summary SHALL omit internal account identifiers.

#### Scenario: A key submits a warmup request

- **WHEN** a key submits a warmup request
- **THEN** each dispatched submission satisfies its key limits and the response reports per-account outcomes without account identifiers.

## MODIFIED Requirements

### Requirement: Warmup traffic is excluded from aggregate accounting

Dashboard aggregates and API-key request-log summaries SHALL exclude warmup rows. Key limits SHALL reserve each submission and settle its upstream usage. Warmup rows SHALL remain queryable in request-log list views.

#### Scenario: Dashboard aggregates ignore warmup rows
- **WHEN** dashboard overview aggregates are computed for a timeframe containing warmup and normal traffic
- **THEN** only non-warmup rows contribute to aggregate request/error/token/cost metrics

#### Scenario: API key usage summaries ignore warmup rows
- **WHEN** API key usage summary/trend endpoints are queried for a key with warmup and normal rows
- **THEN** warmup rows do not contribute to API key request/token/cost usage totals

#### Scenario: Warmup usage settles against a key limit

- **WHEN** a submitted warmup returns input and output counts
- **THEN** the applicable key limit includes the reported counts and the request-log summary excludes the warmup row
