# account-quota-presentation Specification

## Purpose
Governs how account quota windows are presented across the dashboard when an account does not fit the paid 5h/7d shape. Free accounts report a single monthly window, and rendering it as weekly produced wrong bars, trends, donut totals, and assigned-account badges. This capability keeps monthly-only accounts labelled as such, omits zero-credit accounts from window totals they cannot contribute to, and keeps quota refreshes visually stable.

## Requirements

### Requirement: Monthly-only account quota surfaces

When an account's normalized quota model is monthly-only, account-facing quota surfaces SHALL present only the monthly window and MUST NOT render synthetic 5h or 7d bars for that account.

#### Scenario: Account surfaces show only monthly quota
- **WHEN** an account summary carries a normalized monthly quota window with no normalized 5h or 7d windows
- **THEN** the account card, account list row, and account detail usage panel show a single `Monthly` quota bar
- **AND** those surfaces do not render `5h` or `Weekly` bars for that account

### Requirement: Free-account overview quota hides 5h and 7d semantics

Overview and aggregate quota surfaces SHALL treat normalized monthly-only free-account quota as a 30d window and MUST NOT present that account as a weekly-only or dual-window account.

#### Scenario: Overview uses monthly semantics for free accounts
- **WHEN** overview data includes a free account with only a normalized monthly quota window
- **THEN** the overview account quota display shows only the 30d window for that account
- **AND** the account and API navigation progress logic uses monthly-only quota state for that account

### Requirement: Monthly quota remains visible in recent-trend displays

The account usage trend SHALL preserve the recent 7-day trend timeframe while identifying monthly-only quota lines as monthly quota.

#### Scenario: Monthly account trend labels the monthly line
- **WHEN** an account trend view renders a monthly-only free account
- **THEN** the trend legend identifies the quota line as `Monthly`
- **AND** the trend view still identifies itself as a 7-day trend

### Requirement: Zero-credit assigned accounts are omitted from 5h and weekly donut totals

Aggregate quota donuts SHALL omit assigned accounts whose visible assigned credits for the corresponding donut are zero.

#### Scenario: Zero-credit account does not contribute to donut totals
- **WHEN** an assigned account has zero visible credits for a 5h or weekly donut calculation
- **THEN** that account is excluded from the corresponding donut total and legend contributions

### Requirement: Account quota refreshes preserve visual continuity

Account-facing quota surfaces MUST retain the last valid percentage when a
refresh briefly reports an unknown or non-finite value. They MUST keep the
corresponding quota row mounted for the same bounded hold and MUST NOT render
the unknown refresh state as zero. When a later valid percentage arrives, the
visible number and bar MUST ease from the displayed value to the new value at
0.1 percent display resolution. Reduced-motion preferences MUST update the
value without animation. Raw percentages used by sorting and routing MUST stay
unchanged.

#### Scenario: Temporary unknown value does not drain the bar

- **GIVEN** an account quota row displays a valid remaining percentage
- **WHEN** a refresh temporarily reports that percentage as unknown or non-finite
- **THEN** the account card, account list row, and account detail usage panel keep the last valid percentage visible
- **AND** the quota row remains mounted
- **AND** the bar does not drain to zero

#### Scenario: Fresh percentage replaces the held value smoothly

- **GIVEN** an account quota row is displaying a valid or held percentage
- **WHEN** a later refresh reports a different valid percentage
- **THEN** the displayed number and bar ease to the fresh percentage
- **AND** the visible number can change in 0.1 percent increments
- **AND** the raw percentage used by sorting and routing is unchanged

#### Scenario: Reduced motion skips the transition

- **GIVEN** the user prefers reduced motion
- **WHEN** a fresh valid percentage replaces the displayed percentage
- **THEN** the quota surface displays the fresh percentage without animation

### Requirement: Observed monthly quota is independent of plan capacity
The system SHALL normalize a lone primary quota of 40320 through 46080 minutes inclusive as monthly, whether its secondary window is absent or a zero-duration placeholder. Poll and live ingestion SHALL apply the same classification. Account summaries SHALL retain observed monthly duration and remaining percentage regardless of plan credit capacity, and SHALL leave unknown credit estimates null. A newer valid short or weekly quota sample SHALL supersede an older monthly sample for a plan without monthly credit capacity.

#### Scenario: Team monthly observation
- **WHEN** a Team account reports a lone primary quota of 43200 or 43800 minutes with 96 percent used
- **THEN** its summary exposes 4 percent monthly remaining and the observed duration
- **AND** it exposes no synthetic primary or secondary quota and no invented monthly credits

#### Scenario: Zero-duration secondary placeholder
- **WHEN** a monthly primary observation includes a secondary window with zero duration
- **THEN** it is normalized to monthly only

#### Scenario: Paid plan upgrade
- **WHEN** a plan without monthly credit capacity has short or weekly quota observed after its monthly quota
- **THEN** the summary uses the newer short or weekly quota and omits the stale monthly quota

#### Scenario: Ordinary and out-of-band windows
- **WHEN** primary duration is 300, 10080, 40319 or 46081 minutes, or a positive-duration secondary exists
- **THEN** monthly-only normalization does not replace those windows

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

### Requirement: Dashboard monthly quota donut

The dashboard overview SHALL expose `summary.monthlyWindow` for accounts with an effective monthly observation and return null when none report one. It SHALL include the reporting account count, window duration, earliest reported reset, and remaining percentage. When every reporting account has a known capacity, totals SHALL sum their remaining and capacity credits and the percentage SHALL be capacity-weighted. Otherwise the overview SHALL use the mean reported remaining percentage and leave both credit totals null.

#### Scenario: Monthly quota is present

- **WHEN** one or more accounts report a monthly window such as 43,200 minutes
- **THEN** the dashboard shows a monthly donut with the used percentage, earliest reset when known, and only the reporting accounts in its legend
- **AND** a monthly-only pool shows just the monthly donut, while weekly and 5h donuts are included when their windows are present

#### Scenario: Monthly quota is absent

- **WHEN** no in-scope account reports a current monthly window, including after a paid plan supersedes a historical monthly sample
- **THEN** the dashboard omits the monthly donut and retains its existing 5h and weekly layout
