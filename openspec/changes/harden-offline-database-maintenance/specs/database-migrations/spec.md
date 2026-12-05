## MODIFIED Requirements

### Requirement: SQLite recovery MUST fence replacement sidecars

Recovery replacement MUST operate on a direct database path. Recovery MUST reject identical or overlapping database and sidecar paths before mutation, match master journals by literal basename, and remove stale output sidecars before import. It MUST create private output and execute complete dump statements incrementally while holding an exclusive source transaction. Before installation it MUST close source and output handles and verify output integrity. External writers MUST remain stopped through replacement.

Replacement MUST preserve the original main database and its sidecars on installation failure. It MUST clean stale sidecars before releasing the maintenance locks and restore the original data if cleanup fails.

#### Scenario: Committed WAL survives failed installation

- **WHEN** installation of the verified output fails with committed source WAL data
- **THEN** the original database and its WAL rows remain readable at the source path

#### Scenario: Recovered data is installed

- **WHEN** installation succeeds
- **THEN** the verified database opens without stale source or output sidecars and the original is available under a unique backup name

#### Scenario: An active writer cannot cross the fenced snapshot boundary

- **GIVEN** a source connection is open while recovery is replacing the database
- **AND** the external writer closes its connection before recovery releases
  the lock and starts replacement renames
- **WHEN** that connection attempts a write while recovery exports the source
  from the lock-holding transaction
- **THEN** the write MUST fail with the source's exclusive recovery lock held
- **AND** a fresh connection MUST be able to write to the installed database

#### Scenario: Recovery closes handles before Windows renames

- **GIVEN** recovery has prepared an output replacement
- **WHEN** it links the original into its backup and moves the output into place
- **THEN** every source and output connection MUST already be closed before installation
- **AND** the filesystem mutations MUST succeed on a platform with exclusive rename handles

#### Scenario: A busy source fails closed before replacement

- **GIVEN** another process already holds a conflicting SQLite write lock
- **WHEN** recovery cannot acquire its exclusive source lock
- **THEN** recovery MUST fail
- **AND** the source MUST remain at its original path
- **AND** no replacement MUST be installed

#### Scenario: Wildcard names do not broaden cleanup

- **GIVEN** the database basename contains a glob metacharacter
- **AND** an unrelated database has a matching-looking master journal
- **WHEN** recovery cleans the target sidecars
- **THEN** the target journal MUST be removed
- **AND** the unrelated journal MUST remain

#### Scenario: Source and output sidecar namespaces cannot overlap

- **GIVEN** the source or output path is a fixed SQLite sidecar or master
  journal of the other path
- **WHEN** recovery is invoked in either replace or non-replace mode
- **THEN** recovery MUST fail before deleting sidecars, writing output, or
  moving the source

## ADDED Requirements

### Requirement: Private snapshot publication and offline replacement

Startup SHALL publish a complete online snapshot atomically from a private file in the database directory. Retention SHALL keep the newly published file and order older backups by timestamp and numeric sequence. Compaction execution and recovery replacement MUST hold the server lifetime lock and maintenance lock through replacement and cleanup.

#### Scenario: Multiple snapshots share a timestamp

- **WHEN** a new snapshot exceeds the retention limit
- **THEN** the published snapshot remains readable and retention removes the oldest other snapshot

#### Scenario: An idle server owns the lifetime lock

- **WHEN** compaction execution or recovery replacement runs
- **THEN** it fails before changing the source or writing a replacement

### Requirement: Migration replay preserves related rows and visible indexes

The bridge chunk downgrade MUST preserve legacy events and the SQLite foreign-key setting. PostgreSQL concurrent-index repair MUST only consider indexes visible on the migration connection's search path.

#### Scenario: An invalid index shares a name with the visible index

- **WHEN** an invalid index is hidden by a valid index of the same name
- **THEN** migration replay MUST preserve the valid index
