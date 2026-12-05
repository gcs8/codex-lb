## Why

Database hooks need the same credential boundaries as the application, and repeated Helm renders need to preserve the key used to read existing accounts. The two runtime images also need consistent startup behavior.

## What Changes

- Bind database parameters and credentials through the hook environment and clean up completed Jobs.
- Preserve an existing encryption key or require an explicit stable source on a fresh install or offline render.
- Scope scheduling, metrics, disruption budgets, alerts and network rules to their intended workloads.
- Align container startup, observability dependencies and runtime file ownership.

## Impact

A fresh chart-managed install needs a Fernet key. A connected upgrade can reuse its current key. Existing Secret and ExternalSecret installations continue to use their configured sources.
