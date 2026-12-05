## ADDED Requirements

### Requirement: Action dependency review

GitHub Actions dependency updates SHALL require an explicit merge.

#### Scenario: Action dependency review

- **WHEN** Renovate proposes a grouped minor or patch update to Actions
- **THEN** the matching package rule disables automatic merging
