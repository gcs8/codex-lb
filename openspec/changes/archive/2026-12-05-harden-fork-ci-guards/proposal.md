## Why

The integration branch needs the same simplicity checks as main. Forks also inherit upstream release, documentation and stale-item jobs, while a rewritten push may reference an old commit unavailable to the checkout.

## What Changes

- Restrict upstream automation to its owning repository and run the simplicity budget check on integration pushes.
- Recover a push comparison from the event head's first parent when the previous tip is unavailable.
- Select the jobs that consume Rust workspace inputs and cover the temporary pin-utils advisory exception.
