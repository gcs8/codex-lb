# Expire elapsed samples in the /v1/usage aggregate

## Why

When an account stops refreshing, its last weekly sample can keep the aggregate reset in the past and inflate used credits. An account switching between weekly and monthly windows can also appear in both pools while an old reset is still in the future.

## What changes

Port Soju06/codex-lb#2775 to the fork's assignment-scoped aggregate. Resolve monthly and weekly observations before applying reset deadlines. Keep the existing 5h and monthly expiration rules and exclude elapsed weekly samples from the 7d aggregate as proposed in gcs8/codex-lb#30.

## Impact

API-key clients see corrected upstream credit windows in `GET /v1/usage` and its legacy `limits[]` mirror.
