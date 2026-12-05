## REMOVED Requirements

### Requirement: Encoded HTTP bodies are bounded before and after decompression

**Reason**: Generic content decoding now accepts a single encoding.
**Migration**: Send a single supported encoding or an unencoded body.

## ADDED Requirements

### Requirement: Generic HTTP bodies support a single bounded encoding

Generic ingress MUST accept at most one supported Content-Encoding token across all header occurrences. Unsupported and multiple tokens MUST receive HTTP 400 before body reads. Supported gzip, deflate and zstd decoding MUST run off the event loop. Wire and decoded bytes MUST independently respect the route budget including identity. Malformed bodies MUST receive HTTP 400 and over-budget bodies MUST receive HTTP 413. Exact route-owned exceptions MUST retain their authorization and encoding policies.

#### Scenario: Single encoding fits both limits

- **WHEN** a supported encoding and decoded body fit the route budgets
- **THEN** downstream receives the decoded body once

#### Scenario: Encoded raw body exceeds the budget

- **WHEN** a generic-guarded encoded request's raw bytes exceed the applicable budget before decompression
- **THEN** the service returns HTTP 413 before attempting to hold an unbounded encoded body

#### Scenario: Expanded body exceeds the budget

- **WHEN** a generic-guarded encoded request is within the raw budget but expands beyond the applicable decompressed budget
- **THEN** the service returns HTTP 413

#### Scenario: Multiple encoding tokens are refused

- **WHEN** generic ingress receives multiple tokens across one or more encoding headers
- **THEN** it returns HTTP 400 before reading the body

#### Scenario: Invalid compression is rejected

- **WHEN** a generic-guarded request uses an unsupported content encoding or carries malformed compressed bytes
- **THEN** the service returns HTTP 400 without invoking route logic
