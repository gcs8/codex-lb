## ADDED Requirements

### Requirement: Inline image size accounting

Base64 image size estimation SHALL deduct only terminal padding, up to two characters.

#### Scenario: Inline image size accounting

- **WHEN** an inline image exceeds the decoded size limit
- **THEN** the chat request mapper omits that content part
