## ADDED Requirements

### Requirement: Normalized request metadata

Client request IDs used for correlation SHALL contain at most 100 visible ASCII bytes. Invalid values SHALL be replaced for forwarding and response correlation. Logged paths and request-derived rejection reasons SHALL use single-line printable fields. Callback credential query values SHALL be redacted on both canonical and trailing-slash paths. Framework error envelopes SHALL retain protocol headers.

#### Scenario: Normalized request metadata

- **WHEN** the framework supplies a retry or authentication header
- **THEN** the formatted error includes that header
