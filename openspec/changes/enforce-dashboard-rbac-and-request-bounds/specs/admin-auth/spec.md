## ADDED Requirements

### Requirement: Dashboard resources honor independent grants

Account-bearing dashboard reads MUST require accounts:read. Live reset-credit reads MUST also require accounts:write. Key filters and attribution MUST require api_keys:read. Key mutations MUST require api_keys:write and explicit assignments MUST require api_keys:assign. Issuing a fleet grant or rotating a fleet or assignment-scoped key MUST also require api_keys:assign. Firewall inventory and TOTP coverage MUST require security:write. Model-source, automation, sticky-session and telemetry operations MUST require ops:write. Planner reads MUST require accounts:read and mutations MUST require ops:write. Successful automation mutations and planner warm and cancel actions MUST record the actor, action and target. Dashboard log and automation searches MUST accept at most 200 characters and match SQL pattern characters literally.

#### Scenario: Account reader views usage

- **WHEN** an account reader without key inventory access reads usage
- **THEN** the response excludes key identities and rejects key filters

#### Scenario: Dashboard requests follow resource grants

- **WHEN** a session navigates to Reports or Automations
- **THEN** the dashboard MUST offer and load Reports only with accounts:read and Automations only with ops:write
- **AND** it MUST mount and fetch the firewall inventory only with security:write and model-source and telemetry settings only with ops:write
- **AND** a session without accounts:read MUST reach the dashboard fallback without fetching account inventory or activity

#### Scenario: Editing a key preserves usage sections

- **WHEN** an existing API key is edited in the dashboard
- **THEN** the update MUST omit unchanged usage sections and preserve sections outside the selector when the selection changes
