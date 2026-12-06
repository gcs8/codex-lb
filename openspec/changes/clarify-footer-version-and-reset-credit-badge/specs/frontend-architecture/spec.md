## MODIFIED Requirements

### Requirement: Footer version update indicator

The dashboard footer SHALL show the running application version and SHALL display a compact update-available icon next to that version only when the runtime version API confirms a newer stable GitHub release exists. The footer SHALL show the full build identity when the API reports one.

#### Scenario: Newer release is available

- **WHEN** `GET /api/runtime/version` returns `updateAvailable: true` with a `latestVersion`
- **THEN** the footer renders an accessible update icon beside the current version
- **AND** the icon links to `https://github.com/Soju06/codex-lb/releases/latest`
- **AND** the icon title or accessible label includes the latest version

#### Scenario: Version lookup is unavailable

- **WHEN** `GET /api/runtime/version` fails or returns no newer version
- **THEN** the footer continues showing the current version without an update indicator

#### Scenario: Runtime reports a fork build

- **WHEN** the runtime version API returns a build identity with a fork revision
- **THEN** the footer displays the complete identity, including the revision

### Requirement: Dashboard header shows the total available reset-credit count

The dashboard top navigation SHALL render the total available reset-credit count on the Accounts tab, pinned to the tab's upper-right radius. The total SHALL equal the sum of `available_reset_credits` across the current account list data. The badge SHALL display `99+` when the total exceeds 99 and SHALL be hidden when the total is 0. The badge SHALL also be hidden when dashboard setting `show_reset_credit_badges` is disabled. In desktop and mobile navigation the badge SHALL include a reset icon and a localized title and accessible label describing the exact number of available reset credits.

#### Scenario: Accounts tab shows the summed total
- **WHEN** the current account list totals `available_reset_credits` to `14`
- **THEN** the Accounts nav tab displays a badge with `14`

#### Scenario: Accounts tab caps large totals
- **WHEN** the current account list totals `available_reset_credits` to `120`
- **THEN** the Accounts nav tab displays a badge with `99+`

#### Scenario: Accounts tab hides empty totals
- **WHEN** every account reports `available_reset_credits: 0`
- **THEN** the Accounts nav tab displays no reset-credit badge

#### Scenario: Top navigation reset-credit badge visibility follows settings

- **GIVEN** the settings API returns `show_reset_credit_badges: false`
- **AND** account summaries report available reset credits
- **WHEN** the top navigation renders
- **THEN** the Accounts navigation reset-credit badge is absent

#### Scenario: Capped badge describes the exact credit total

- **WHEN** the badge displays `99+` for 120 available reset credits
- **THEN** its title and accessible label identify 120 available reset credits in the dashboard language
