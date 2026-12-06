## ADDED Requirements

### Requirement: Container build identity in the runtime version API

Both Docker image variants SHALL accept an optional `APP_BUILD_VERSION` build argument. The runtime version API SHALL return a supplied nonblank identity as `currentVersion` and SHALL use the package version when the identity is absent or blank. Update availability SHALL continue to be determined from the package version.

#### Scenario: Publisher identifies a fork image

- **WHEN** an image is built with `APP_BUILD_VERSION=fork-e63e364cf698`
- **THEN** `GET /api/runtime/version` reports `currentVersion: "fork-e63e364cf698"` even if the upstream release lookup fails

#### Scenario: Image or package install without a build identity

- **WHEN** the build identity is absent or blank
- **THEN** the endpoint reports the package version
