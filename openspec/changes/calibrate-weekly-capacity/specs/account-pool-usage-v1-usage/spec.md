## ADDED Requirements

### Requirement: Weekly calibration from attributed requests

The system SHALL measure per-account weekly capacity from up to twelve recent weekly windows in the current allowance pricing era, grouping resets within five seconds, requiring an eight-point rise, and summing successful non-warmup subscription allowances while excluding stale-priced or over-five-percent-unpriced windows. It SHALL drop estimates below one quarter of the median and share the survivor median across accounts, pools, and pace.

#### Scenario: One window reflects external usage

- **GIVEN** qualifying estimates of 500, 8,000 and 10,000 credits
- **WHEN** capacity is refreshed
- **THEN** the measurement SHALL be 9,000 credits from two windows with medium confidence

### Requirement: Weekly calibration plan and retention boundaries

The system SHALL bind each weekly calibration to the account's canonical subscription plan, invalidate stored calibration and pre-change observations when the plan changes, and exclude stretches starting at or before the active request-log retention frontier.

#### Scenario: Subscription plan changes after calibration

- **GIVEN** an account with a stored calibration for `pro`
- **WHEN** the account's plan changes to `plus`
- **THEN** stored calibration SHALL clear immediately and recalibration SHALL exclude observations recorded before the plan change

#### Scenario: Stretch crosses request-log retention frontier

- **GIVEN** request-log retention is configured for 30 days and a weekly stretch started 33 days ago
- **WHEN** capacity is refreshed
- **THEN** that straddling stretch SHALL be excluded from calibration
