## ADDED Requirements

### Requirement: Administrator password setup authorization

In standard mode, local or token-based initial setup SHALL be available only while the installation does not require dashboard authentication. In standard mode once authentication is required, and for every trusted-header setup, the caller SHALL be an authenticated account with users:manage, fresh step-up verification and authority to delegate all admin grants. Shared-token validation SHALL report a configured local password before evaluating a stored token hash.

#### Scenario: Established identity configuration

- **WHEN** a dashboard account requests creation of a local administrator password on an installation requiring sign-in
- **THEN** the service verifies the account, step-up and delegation before creating the credential

### Requirement: Identity policy delegation and freshness

Reordering provider mappings SHALL require delegation authority for both roles in each pair whose relative precedence changes. A provider policy update that activates or changes role handouts SHALL require delegation authority over the affected mappings. Enabling a provider SHALL also check its effective default roles and require full admin delegation if email linking will be active. Enabling email linking SHALL require full admin delegation. Committing provider changes SHALL invalidate cached identity decisions locally and on peers.

#### Scenario: Mapping precedence update

- **WHEN** the relative order of two rules changes
- **THEN** the caller must be able to delegate the grants of each rule

### Requirement: Owned keys follow no-match demotion

Changing an account to its no-match role or disabling it on no match SHALL deactivate its active proxy keys in the account transaction. After commit the service SHALL invalidate those key hashes locally and notify peers through the API key namespace.

#### Scenario: Identity no longer matches a role

- **WHEN** resolution applies a no-match account change
- **THEN** subsequent key validation reflects the committed deactivation

### Requirement: Archive and upstream routing permissions

Changing the archive override, upstream routing toggle or default pool, or writing an account proxy binding SHALL require security:write and the dashboard mutation step-up check. The settings response SHALL expose the archive directory only to callers with security:write.

#### Scenario: Archive configuration visibility

- **WHEN** a principal reads the dashboard settings
- **THEN** the response includes the configured archive directory only with the required grant
