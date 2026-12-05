## ADDED Requirements

### Requirement: File registration ownership

File registration SHALL associate the file with its API-key scope and upstream account. Finalize and Responses file references SHALL require the same scope for live pins. Authenticated finalize and Responses requests SHALL require a live pin for every referenced file. Legacy pins SHALL belong to the anonymous scope.

#### Scenario: A registered file is finalized on another replica

- **WHEN** a registered file is finalized on another replica
- **THEN** the replica verifies the stored scope before upstream dispatch.
