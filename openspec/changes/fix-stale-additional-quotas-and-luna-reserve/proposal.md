## Why

Retired meters remain on accounts and an unused reserve appears to be counting down. An empty upstream quota list can also erase the date reserve was last seen.

## What Changes

Age additional windows from their sample timestamps. Preserve the last Luna Reserve sample and expose its availability in the account response. Bound the reset grace period in all dashboard languages.

## Impact

Account summaries, usage refresh, pooled quota reporting, routing evidence and the account usage panel. No migration or configuration required.
