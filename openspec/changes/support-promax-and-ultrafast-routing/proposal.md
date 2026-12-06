## Why

Fork issue #44 tracks Pro 500 recognition and weekly allowances. The bootstrap catalog and enforced-tier fallback can currently send an Ultrafast request to an account without the entitlement.

## What Changes

- Recognize Pro Max, update Pro weekly quota defaults and preserve per-account overrides.
- Require Pro Max before per-account discovery and positive per-account tier evidence after discovery.
- Normalize Ultrafast model aliases across subscription ingress and preserve the tier through dispatch.

## Impact

Account eligibility, quota reporting, warmup planning and the displayed Pro Max plan name change without operator configuration.
