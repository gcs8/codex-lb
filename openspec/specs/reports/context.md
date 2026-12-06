# Report session counts

Sessions answer when clients such as Codex were active even if they supplied no conversation IDs. Daily counts use the report timezone. For example, a session active on both Monday and Tuesday contributes one to each day and one to the combined range.

Hourly report rollups preserve conversations and usage totals. Session IDs are available only on retained request logs, so a historical day can show requests and zero sessions after retention removes its raw rows.

The dashboard prefers the conversation average when it has conversations. For session-only traffic it counts requests carrying a session ID in the same window as the distinct-session denominator. Requests with neither identifier do not affect either average.
