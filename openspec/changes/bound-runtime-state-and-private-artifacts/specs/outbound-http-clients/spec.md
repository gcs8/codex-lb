## ADDED Requirements

### Requirement: Printable multipart media types

Native multipart content types SHALL contain only printable characters.

#### Scenario: Printable multipart media types

- **WHEN** a multipart file is serialized
- **THEN** the media type occupies one header field
