## Why

A request can retry on several accounts while holding one API-key reservation. Cleanup and health updates need the same ordering across transports.

## What Changes

Preserve reservation ownership through retries, close streams and leases on interrupted requests, and fence bridge ownership changes and recovery probes.

## Impact

Affects proxy routing, stream translation and durable bridge persistence.
