## Why

Continuity and usage decisions must retain the account and API key established for each request across transports and recovery.

## What Changes

- Scope file ownership, sticky selection and durable transcripts to the calling key.
- Preserve required account ownership during recovery and bind forwarded requests to their authentication context and issue time.
- Apply current key policy, admission and usage limits to proxy transports and scope reported upstream capacity.

## Impact

Changes proxy request routing, the shared file pin table, internal bridge forwarding and the client warmup summary.
