## Why

Dashboard polls record whole-percent quota counters roughly every 30–40 seconds. Per-row EWMA drains a real step down to floating-point noise while the fleet tile still sees meaningful demand (gcs8/codex-lb#4).

## What Changes

- Use the same six-hour observed usage rate for account depletion, weekly forecast and fleet runway.
- Fetch every sample in the observation window on both database backends, including weekly-only primary streams.
- Warn when an individual account runs out before reset on recent or week-to-date usage, even when other accounts can cover demand.

## Impact

The dashboard gets an additive account-warning field. The settings budget, database schema and seven-day demand query are unaffected.
