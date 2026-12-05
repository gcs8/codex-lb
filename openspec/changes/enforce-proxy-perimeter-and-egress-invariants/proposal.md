## Why

Proxy HTTP routes, account-bound operations and identity-provider requests need consistent rules for request identity, input validation and outbound destinations.

## What Changes

Validate file IDs, enforce the allowlist on mounted proxy routes, use socket peers for locality and trusted headers, honor account routes, bound image downloads, constrain model-source forwarding and validate identity-provider destinations at connection time.

## Impact

Affects files-upload-protocol, api-firewall, admin-auth, upstream-proxy-routing and model-source-routing. Uses existing settings.
