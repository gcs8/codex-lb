## ADDED Requirements

### Requirement: Daily report session counts

Each daily row returned by `GET /api/reports` SHALL include `sessions`, the number of distinct session IDs on retained requests in that report day. Session ID eligibility and traffic filters SHALL match the report summary. The Daily Breakdown table and CSV SHALL show Sessions immediately after Conversations, including zero for days with no matching sessions.

#### Scenario: A session spans local report days

- **WHEN** the same session makes two matching requests on the first local day and one on the second
- **THEN** both daily rows SHALL report one session and the range summary SHALL report one session

### Requirement: Dashboard session average

When the dashboard conversation count is zero and the session count is positive, the conversations and sessions tile SHALL show the number of session-bearing requests divided by distinct sessions in the same timeframe, to one decimal place, labeled as requests per session. With conversations present the tile SHALL show the existing requests-per-conversation average. With neither identity present it SHALL show an em dash.

#### Scenario: Traffic with and without session IDs

- **WHEN** three eligible requests carry two distinct session IDs, another request carries neither ID, and none carries a conversation ID
- **THEN** the tile SHALL display an average of 1.5 requests per session
