## ADDED Requirements

### Requirement: Dashboard session data and controls

The dashboard SHALL discard prior session data on sign-out, unauthorized responses, account changes and reduced permissions. Account reads, exports, proxy settings, automation writes and personal sign-in controls SHALL follow their respective grants. Privacy Mode SHALL conceal account labels in burn projections, sticky sessions and cache probe results. External navigation URLs SHALL use HTTP or HTTPS.

#### Scenario: Permission scope decreases
- **WHEN** a session loses a granted scope
- **THEN** the dashboard discards cached responses from the previous scope

### Requirement: Dashboard interaction recovery

The dashboard SHALL initialize with unavailable preference storage, isolate lazy key dialogs, serialize OAuth polling, discard superseded flow results, release step-up waiters and show recoverable initial read errors. Quota override edits SHALL persist through failed resets. All supported locales SHALL label reset-credit permission controls. Automatic and default service tiers SHALL compare as equivalent for mismatch display.

#### Scenario: Account quota reset fails
- **WHEN** a quota reset request fails
- **THEN** the editor retains its values and the page displays the error

#### Scenario: A dashboard write fails
- **WHEN** an operator action fails
- **THEN** its error is handled by the initiating form or mutation and the operator can retry

#### Scenario: Dashboard navigation or language changes during step-up
- **WHEN** the pathname or language changes while the step-up dialog is mounted
- **THEN** the dashboard SHALL keep the pending challenge open
- **AND** unmounting the dialog SHALL release any outstanding requests as unverified
