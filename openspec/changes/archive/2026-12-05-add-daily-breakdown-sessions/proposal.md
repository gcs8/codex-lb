## Why

Codex clients can send a session ID on every request without sending a conversation ID. Operators can see those sessions in the Reports summary but cannot tell which days they were active or how many requests each session handled on average.

## What Changes

- Return distinct daily session counts with the existing report filters and local-day boundaries.
- Show Sessions next to Conversations in the daily table and its CSV export.
- Use session-bearing requests per distinct session for the dashboard average when the conversation count is zero.

## Impact

- Affected specs: reports
- Affected code: report aggregation, dashboard usage metrics, daily table, CSV and translations
