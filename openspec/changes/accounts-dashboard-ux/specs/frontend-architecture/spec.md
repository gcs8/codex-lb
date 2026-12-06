## ADDED Requirements

### Requirement: Sequential multi-file account import

Only operators with account write permission SHALL be able to import. The Accounts import dialog SHALL accept one or more auth.json files and send them sequentially in selection order through the existing single-file import callback. It SHALL disable selection and submission and prevent dialog dismissal while imports run. The dialog SHALL close and clear selection only after every selected file succeeds. A failure SHALL keep the dialog open, retain the failed and unattempted files for retry, and exclude already successful files from retries. The existing API multipart contract and successful-import refresh behavior SHALL remain unchanged.

#### Scenario: Successful batch

- **WHEN** an operator selects multiple files and submits
- **THEN** each file is imported once in selection order
- **AND** the dialog closes and clears selection after all succeed

#### Scenario: Partial failure and retry

- **WHEN** a later file fails after an earlier file succeeds
- **THEN** subsequent files are not attempted
- **AND** the dialog retains only failed and unattempted files for retry

#### Scenario: In-flight controls

- **WHEN** an import is pending
- **THEN** the file input and submit action remain disabled

### Requirement: Account sorting by status and remaining quota

The Accounts sort selector SHALL offer ascending and descending ordering by status and remaining 5-hour, weekly, and monthly quota percentages. Status order SHALL be active, paused, rate-limited, quota-exceeded, reauthentication-required, then deactivated; descending reverses this order. Missing quota values SHALL sort after known values in both directions, and zero SHALL be treated as a known value. Ties SHALL use the existing deterministic reset-time, name, and account-ID order. The selected ordering SHALL apply before filtering and SHALL remain selected while the Accounts page is mounted. Existing sort modes and the default SHALL retain their behavior.

#### Scenario: Lowest remaining monthly quota
- **WHEN** the operator selects lowest remaining monthly quota
- **THEN** an account at zero percent appears before one at 80 percent
- **AND** an account with unknown monthly quota appears after both

#### Scenario: Highest remaining quota
- **WHEN** the operator selects highest remaining quota
- **THEN** known values appear in descending order and missing values remain last

#### Scenario: Status order and filtering
- **WHEN** the operator selects active-first status ordering and filters the account list
- **THEN** the selected mode remains active and active accounts precede paused accounts

### Requirement: Accounts page supports filtering by plan

The Accounts page SHALL provide a plan filter populated from the account pool. The filter SHALL label prolite and promax accounts as Pro Lite and Pro Max, respectively, and group either spelling with its display name. The plan filter SHALL combine with the existing search and status filters.

#### Scenario: Filter accounts by plan and status

- **WHEN** an operator selects Plus and Active
- **THEN** the list shows active Plus accounts that match the current search

### Requirement: Accounts page remembers the selected sort

The Accounts page SHALL remember the selected sort in the current browser. When the saved sort is unavailable or unsupported, the page SHALL use the default sort.

#### Scenario: Restore a selected sort

- **WHEN** an operator changes the sort and reloads the Accounts page
- **THEN** the previously selected sort is applied

## MODIFIED Requirements

### Requirement: Accounts list orders by next reset
In reset time soonest-first mode, the Accounts page account list SHALL order accounts by the earliest upcoming quota reset timestamp among the rendered quota windows. Accounts without any reset timestamp SHALL sort after accounts with a reset timestamp. When reset timestamps are equal or unavailable, the list MAY fall back to a stable text-based order.

#### Scenario: Earlier reset sorts first
- **WHEN** reset time soonest-first is selected and one account has an earlier quota reset time than another
- **THEN** the earlier-reset account appears before the later-reset account

### Requirement: Accounts list supports explicit sort modes

The Accounts page account list SHALL expose sort modes for reset time
soonest-first, reset time latest-first, account name ascending, and account name
descending. The default sort mode SHALL be Most reset credits. The
same selected sort mode SHALL apply to both the rendered account list and the
page-level selected-account fallback.

#### Scenario: Reset soonest sorts finite resets ascending

- **WHEN** the operator selects reset time soonest-first
- **THEN** accounts with the earliest upcoming visible quota reset sort first

#### Scenario: Reset latest sorts finite resets descending

- **WHEN** a user selects reset time latest-first
- **THEN** accounts with later upcoming visible quota resets sort before
  accounts with earlier upcoming visible quota resets
- **AND** accounts without an upcoming visible reset timestamp sort after
  accounts with finite upcoming reset timestamps

#### Scenario: Name sort modes order by account label

- **WHEN** a user selects account name ascending or descending
- **THEN** the account list orders accounts by display name, email, or account
  identifier in the selected direction
