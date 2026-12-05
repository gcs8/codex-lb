## ADDED Requirements

### Requirement: Image work follows bounded admission

Backend JSON image edits MUST enforce the generic body budget, at most 16 images and an aggregate 16 MiB decoded-image budget. Supported image edits and generations MUST apply opportunistic subscription admission before reserving quota.

#### Scenario: Image work is deferred

- **WHEN** subscription admission defers an image request
- **THEN** no image reservation or upstream request starts
