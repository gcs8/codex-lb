## ADDED Requirements

### Requirement: Additional quota sample lifetime

The account summary SHALL omit additional windows when their latest observation is older than their duration, using seven days when the duration is unknown. Quotas with no current windows SHALL disappear along with their routing badge, except for Luna Reserve. For additional resets up to five minutes overdue the panel SHALL show a localized resetting label. Beyond five minutes it SHALL show a localized no-recent-data label.

#### Scenario: Retired Spark ages out
- **WHEN** neither Spark window has been reported within its duration
- **THEN** the account summary and panel omit Spark, including its policy badge

#### Scenario: Overdue reset on a recent reading
- **WHEN** an additional window has a current sample but a reset six minutes in the past
- **THEN** the panel shows no recent data in the selected language

### Requirement: Luna Reserve availability

The account API SHALL identify a reported `gpt_reserve` as Luna Reserve and return its latest observation time and state. When all current windows report zero usage and rolling or unstarted resets, the panel SHALL show a localized standby message explaining that reserve follows the weekly limit, without a countdown. Current positive usage or a fixed reset SHALL retain the normal usage and reset display. If all reserve windows are stale the panel SHALL keep the row with a localized not-offered-since date and omit usage, policy badges and countdowns.

#### Scenario: Omitted reserve returns
- **WHEN** upstream omits a previously reported reserve, including in an empty quota list
- **THEN** its last observation time is retained and the row shows the not-offered state after its window expires
- **AND** the next observation restores standby or active presentation

#### Scenario: Rolling reset on an unused reserve
- **WHEN** a current unused reserve reports a reset approximately one window after its sample
- **THEN** the account panel shows standby without a countdown
