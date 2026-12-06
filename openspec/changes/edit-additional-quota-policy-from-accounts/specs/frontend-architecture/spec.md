## ADDED Requirements

### Requirement: Edit an additional quota routing policy from Accounts

The Accounts detail panel SHALL let dashboard settings writers set a registered, offered additional quota's global routing override to `burn_first`, `normal`, `preserve` or `inherit`. The selector SHALL distinguish an explicit override from the effective default and use the selected dashboard language. Each edit SHALL preserve the other quota overrides and use the settings version returned by the server.

#### Scenario: Restore a quota default
- **WHEN** a settings writer selects Use default on the Spark quota
- **THEN** the dashboard removes the Spark key from the saved overrides and displays its effective registry policy

#### Scenario: Read-only quota presentation
- **WHEN** a user without settings write access views the quota
- **THEN** the existing effective policy presentation remains read-only
- **AND** a `not_offered` reserve row has neither a policy badge nor a selector for any user
