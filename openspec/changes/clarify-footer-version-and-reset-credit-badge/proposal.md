## Why

A fork image displays only its package version in the dashboard. The Accounts navigation badge can also be mistaken for the number of accounts.

## What Changes

- Let image publishers supply the version shown by the runtime API and footer.
- Identify the reset-credit total in desktop and mobile navigation with the existing reset icon and a localized description.

## Impact

Affects both Docker image variants (baking optional `APP_BUILD_VERSION` into `/app/BUILD_VERSION` with zero runtime env reads), runtime version reporting (`GET /api/runtime/version` only; `X-App-Version` and telemetry continue reporting the package version), and dashboard navigation. Existing installs use their package version without additional configuration.
