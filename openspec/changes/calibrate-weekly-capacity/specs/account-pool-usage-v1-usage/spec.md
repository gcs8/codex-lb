## ADDED Requirements

### Requirement: Weekly calibration from attributed requests

The system SHALL measure per-account weekly capacity from recent weekly observations within the current allowance pricing era. It SHALL group reset timestamps within five seconds, require a rise of at least eight percentage points, and sum successful, visible, non-warmup subscription allowances during the stretch. Windows with stale pricing or more than five percent unpriced tokens SHALL be excluded. Among up to twelve recent windows it SHALL reject estimates below one quarter of the initial median and retain the median of the survivors. Account, scoped pool and dashboard pace calculations SHALL use the same effective weekly capacity.

#### Scenario: One window reflects external usage

- **GIVEN** qualifying estimates of 500, 8,000 and 10,000 credits
- **WHEN** capacity is refreshed
- **THEN** the measurement SHALL be 9,000 credits from two windows with medium confidence
