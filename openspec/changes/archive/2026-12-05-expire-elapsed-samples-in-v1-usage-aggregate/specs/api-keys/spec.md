## MODIFIED Requirements

### Requirement: API keys can read their own `/v1/usage`

The system SHALL expose `GET /v1/usage` for self-service usage lookup by API-key clients. The route MUST require a valid API key in the `Authorization` header using the Bearer authentication scheme even when `api_key_auth_enabled` is false globally. The response MUST include only data for the authenticated key and explicitly visible aggregate upstream quota sections, and MUST return:

- `request_count`
- `total_tokens`
- `cached_input_tokens`
- `total_cost_usd`
- `limits[]` containing limits configured on the authenticated API key, with `limit_type`, `limit_window`, `max_value`, `current_value`, `remaining_value`, `model_filter`, `reset_at`, and `source`. When no API-key limits are configured and aggregate upstream quota details are visible to the caller, `limits[]` MAY mirror those aggregate upstream credit windows for legacy client compatibility.
- `upstream_limits[]` containing aggregate upstream Codex credit windows when available, with the same fields and `source: "aggregate"`, subject to the key's `usage_sections` containing `upstream_limits`
- `account_pool_usage` containing `primary` and `secondary` float remaining percentages, subject to the key's `usage_sections` containing `account_pool_usage`

Validation failures MUST use the existing OpenAI error envelope used by `/v1/*` routes.

After weekly-only normalization, primary and monthly aggregate samples whose known `reset_at` is at or before the current time MUST be projected as zero usage with no reset deadline, without rewriting or deleting historical rows. Duration and capacity MUST remain unchanged by this projection. Samples with no known reset MUST retain their existing meaning. A window with no remaining reset deadline MUST be omitted from aggregate limits. For the 7d aggregate, a normalized weekly sample whose known reset is at or before the current time MUST contribute neither capacity, usage nor a reset deadline. These aggregate rules MUST preserve stored history, account pool percentages, quota admission, assignment scopes, section visibility and key-specific usage and configured limits.

#### Scenario: Missing API key is rejected

- **WHEN** a client calls `GET /v1/usage` without a Bearer token
- **THEN** the system returns 401 in the OpenAI error format

#### Scenario: Invalid API key is rejected

- **WHEN** a client calls `GET /v1/usage` with an unknown, expired, or inactive Bearer key
- **THEN** the system returns 401 in the OpenAI error format

#### Scenario: Key with no usage returns zero totals

- **WHEN** a valid API key with no request-log usage calls `GET /v1/usage`
- **THEN** the system returns `request_count: 0`, `total_tokens: 0`, `cached_input_tokens: 0`, `total_cost_usd: 0.0`

#### Scenario: Usage is scoped to the authenticated key

- **WHEN** multiple API keys have request-log history and one of them calls `GET /v1/usage`
- **THEN** the response includes only the usage totals and limits for that authenticated key

#### Scenario: Upstream limits are separate from API-key limits

- **WHEN** an API key with its own limit calls `GET /v1/usage`
- **AND** upstream Codex aggregate usage data exists
- **THEN** `limits[]` contains the API-key limit values
- **AND** `upstream_limits[]` contains the aggregate Codex credit windows

#### Scenario: Upstream limits are mirrored for legacy clients without API-key limits

- **WHEN** an API key without its own limits calls `GET /v1/usage`
- **AND** upstream Codex aggregate usage data is visible to the key
- **THEN** `upstream_limits[]` contains the aggregate Codex credit windows
- **AND** `limits[]` contains the same aggregate Codex credit windows for legacy client compatibility

#### Scenario: Self-usage works while global proxy auth is disabled

- **WHEN** `api_key_auth_enabled` is false and a client calls `GET /v1/usage` with a valid Bearer key
- **THEN** the system still authenticates that key and returns the self-usage payload

#### Scenario: Silent primary or monthly sample cannot poison a live aggregate reset

- **GIVEN** one account has an elapsed primary or monthly reset and another has a future reset in that window
- **WHEN** the client reads visible aggregate limits
- **THEN** the window uses the future reset and only live samples contribute used credits
- **AND** the elapsed sample retains its capacity and its stored historical values

#### Scenario: All primary or monthly samples have elapsed

- **WHEN** every known reset in a primary or monthly aggregate window is at or before now
- **THEN** that window is omitted rather than receiving an invented reset

#### Scenario: Weekly-only history does not create a short window

- **GIVEN** an account reports a weekly window in the primary slot
- **WHEN** the aggregate normalizes and projects historical rows
- **THEN** the row remains secondary and does not create a primary limit
- **AND** an exhausted elapsed weekly sample is not made free by aggregate expiration

#### Scenario: Only live weekly samples have capacity after a reset

- **GIVEN** two Plus accounts with default tiers, one with an elapsed weekly reset and one with a future weekly reset at 20% used
- **WHEN** the key reads its visible aggregate limits
- **THEN** the 7d limit SHALL have the live account's reset, 1,764 maximum credits and 353 used credits
- **AND** if both weekly resets have elapsed, the 7d limit SHALL be omitted

#### Scenario: A Free account switches between monthly and weekly windows

- **GIVEN** a Free account has monthly and weekly samples with future resets, with the weekly sample in either storage slot
- **WHEN** the key reads its visible aggregate limits
- **THEN** a sample recorded more than five seconds after its sibling SHALL supersede the older window
- **AND** when the samples are within five seconds of each other, both windows SHALL contribute
