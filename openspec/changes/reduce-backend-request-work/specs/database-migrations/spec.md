## ADDED Requirements

### Requirement: Account lookup indexes

The database SHALL index account identifiers in bridge sessions, automation runs and hourly report rollups and SHALL index additional usage history by account identifier and descending recording time.

#### Scenario: Upgrade an existing database

- **WHEN** the database upgrades across the account lookup index revision
- **THEN** the four indexes are available without rewriting application records

#### Scenario: Downgrade the index revision

- **WHEN** the database downgrades to the parent revision
- **THEN** the four added indexes are removed and historical records remain readable

#### Scenario: Upgrade or downgrade a PostgreSQL database serving traffic

- **WHEN** the revision creates or drops an account lookup index on PostgreSQL
- **THEN** it uses concurrent index DDL outside the migration transaction
- **AND** retrying an interrupted build replaces an invalid index before completing the upgrade
