## ADDED Requirements

### Requirement: Dashboard usage status has a lightweight read path

The status bar SHALL poll `GET /api/dashboard/usage-sync` with the same accounts-read permission and the same nullable `lastSyncAt` value as the overview. Mounting the status bar alone SHALL NOT initiate an overview request.

#### Scenario: Direct navigation to settings

- **WHEN** a user with accounts-read permission opens settings directly
- **THEN** the status bar can display the latest usage synchronization time without loading overview aggregates

### Requirement: Optional translations load on demand

The frontend SHALL include English in its initial resources and load Korean and Simplified Chinese on demand, including when a supported language is detected at startup.

#### Scenario: Switch to Korean

- **WHEN** the user selects Korean from the English dashboard
- **THEN** the Korean resources load and the dashboard updates its translations and document language
