## Why

The burn rate added in #100 divides by the whole observed span, including time across a quota reset where nothing can be measured. It reads low right after a reset. Two rows on either side of a reset read as zero burn, and a switch between the 5-hour and weekly windows adds both together.

## What Changes

Count only intervals inside one quota period and of the current window length, for the usage and for the time. A falling counter marks a reset even without a timestamp. Without such an interval there is no reading.

## Impact

Dashboard burn rate, forecast and exhaustion time. Account selection does not use them. Same code as Soju06/codex-lb#2879.
