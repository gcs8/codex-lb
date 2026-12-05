## Why

Snapshot rotation must keep the latest completed copy. Offline replacement must respect an idle server's lifetime lock and preserve committed data on installation failure.

## What Changes

Publish private snapshots atomically, stream and verify recovered databases, and fence offline maintenance. Dispose replaced background pools, bound historical backfill transactions, preserve bridge event rows during downgrade and limit index repair to visible indexes.

## Impact

The SQLite maintenance commands, startup and ten historical migration bodies change. The revision identifiers and graph stay intact.
