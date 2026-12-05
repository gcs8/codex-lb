## Why

The account's block marker stores whole UTC seconds. Reset discovery can select a fractional sample in that second, then guarded recovery rejects it even when a later sample proves the weekly window reset.

## What Changes

- Start the persisted history search at the first whole second after the block.
- Apply that boundary to matching baselines in every quota slot before deciding whether the deadline identifies a unique slot.
- Cover the boundary in resolver, reconciliation and database-backed scheduler tests.
