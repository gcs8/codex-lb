## ADDED Requirements

### Requirement: Private diagnostic artifacts

The service SHALL create key, recovered archive, response dump and traffic capture files with owner-only access. Concurrent initialization SHALL publish one complete master key. Response dumps SHALL redact credential headers and run file operations off the event loop.

#### Scenario: Private diagnostic artifacts

- **WHEN** a response dump is written
- **THEN** both payload and metadata are private from creation
