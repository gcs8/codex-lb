## ADDED Requirements

### Requirement: Database hooks bind credentials and identifiers separately

The chart SHALL source hook passwords and migration URLs from Kubernetes Secrets. Database initialization SHALL validate database and role identifiers at render time, bind SQL parameters, stop on SQL errors, and provide writable temporary storage. Migration and workload encryption-key volumes SHALL specify mode 0400.

#### Scenario: Initialize multiple databases
- **WHEN** an operator enables external database initialization
- **THEN** each configured role and database receives its configured grants, including on a repeated run
- **AND** the database passwords appear only in Secrets

#### Scenario: Finish a migration
- **WHEN** a migration Job succeeds
- **THEN** Helm removes the Job

### Requirement: Chart-managed encryption keys remain stable

The chart SHALL use the configured encryption key or reuse the current Secret key on connected upgrades. Rendering without either source SHALL require the operator to supply a key or select an existing or externally managed Secret.

#### Scenario: Reconcile a release
- **WHEN** the same credential values are rendered twice offline
- **THEN** the application Secret and its rollout checksum are identical

### Requirement: Workload policies use release and component scope

The metrics Service, production topology spread and disruption budget SHALL select application workload pods. The chart SHALL allow metrics ingress only when enabled, restrict its test pod ingress rule to the application port, honor the workload service account token setting, and scope bundled alerts to the release namespace.

#### Scenario: Render a monitored workload
- **WHEN** the chart enables monitoring
- **THEN** the metrics Service and disruption budget select the workload and exclude migration pods
- **AND** the namespace selector in alert expressions matches the release namespace

### Requirement: Container startup and packaging parity

Both images SHALL include metrics and tracing dependencies and the OpenSSL legacy provider. The runtime user SHALL have read access to application code and write access to its data directory. Both entrypoints SHALL migrate once by default, respect the startup migration switch and launch the application with in-process migration disabled.

#### Scenario: Delegate migration to a Job
- **WHEN** startup migration is disabled
- **THEN** the distroless entrypoint launches the application directly
