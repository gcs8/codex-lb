## Why

Streaming routes can acquire resources before the downstream body begins. The response and transport need an explicit owner during that interval.

## What Changes

- Carry stream cleanup ownership across the initial response write.
- Retain private SOCKS session ownership until handoff.

## Impact

Proxy admission and upstream routing.
