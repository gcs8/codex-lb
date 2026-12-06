## MODIFIED Requirements

### Requirement: Projection history reads are bounded per account

Overview and projections MUST read every sample within the account quota window and the wider of the six-hour burn and configured smoothing windows, ordered oldest first. Both PostgreSQL and SQLite MUST bound the fetched history by time. A fixed number of recent rows MUST NOT truncate this interval.

#### Scenario: Weekly-only account records dense samples in the primary stream
- **WHEN** the primary stream carries a weekly quota with more than 64 samples in the recent burn window
- **THEN** both endpoints MUST use the full time window including flat rows and earlier changes
- **AND** a five-hour account in the same batch MUST remain bounded by its own quota window

#### Scenario: Capped probes stay index-only
- **GIVEN** usage history rows for multiple accounts and a populated visibility map
- **WHEN** the capped per-account probe shape is EXPLAINed on PostgreSQL with sequential and bitmap scans disabled
- **THEN** the plan MUST serve each probe as an Index Only Scan over the covering indexes with no sequential scan of `usage_history`

#### Scenario: SQLite snapshot cache keeps the shared floor
- **GIVEN** an uncapped history fetch on the SQLite backend served through its snapshot cache
- **WHEN** per-account cutoffs are supplied without a per-account row cap
- **THEN** the SQLite snapshot-cache read MAY keep the shared floor and MAY ignore cutoffs
- **AND** per-account trimming in the caller MUST still bound each account's slice

#### Scenario: SQLite capped probes use composite index without temporary B-tree
- **GIVEN** usage history rows for multiple accounts in a SQLite database
- **WHEN** the capped per-account probe shape is EXPLAINed on SQLite
- **THEN** the plan MUST serve each probe using `idx_usage_window_account_latest` or `idx_usage_window_account_time_covering` (or raw-window twins) and MUST NOT use a temporary B-tree for sorting
