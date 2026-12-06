## Why

Operators importing several accounts must reopen the file chooser for every file. Larger account pools also need a way to find a plan and compare accounts by quota or status.

## What changes

- Submit selected auth files sequentially with retry from the first failure.
- Add status and per-window quota sort modes to Accounts and remember the operator's choice locally.
- Combine a pool-derived plan filter with search and status.

## Impact

The changes use the existing Accounts UI, dashboard permissions and single-file import endpoint.
