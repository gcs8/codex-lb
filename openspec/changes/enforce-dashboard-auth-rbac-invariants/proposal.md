## Why

Dashboard mutations that confer administrator access, change identity resolution, or configure protected operational settings need consistent permission and credential checks.

## What Changes

- Scope initial password setup to first-run installations and require verified admin delegation on configured installations.
- Apply delegation checks to mapping precedence and provider policy, and refresh identity resolution after provider edits.
- Deactivate owned proxy keys as part of a mapping-driven no-match demotion.
- Bind archive and upstream routing controls to the security permission.

## Impact

Affects dashboard authentication, provider management, role mappings and settings. Uses existing grants, storage and cache namespaces.
